#ifndef UNICODE
#define UNICODE
#endif
#define _WIN32_WINNT 0x0A00
#define _UNICODE
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winhttp.h>
#include <shellapi.h>
#include <commctrl.h>
#include <wchar.h>
#include <stdlib.h>

#define ID_SERVER 101
#define ID_ROLE 102
#define ID_SAVE 103
#define ID_OPEN 104
#define ID_RETRY 105
#define WM_HEALTH (WM_APP + 1)
#define APP_CLASS L"ReInspectRemoteDesktop2"
#define REG_PATH L"Software\\ReInspect\\Desktop"

static HWND window, serverEdit, roleCombo, statusLabel, openButton;
static HFONT font, headingFont;
static HANDLE worker, mutex;
static HINTERNET volatile activeSession;
static volatile LONG closing;
static wchar_t server[512];
static BOOL configured, connected;
static unsigned generation;
static unsigned uiDpi=96;
static const wchar_t *paths[] = { L"/admin/", L"/manager/", L"/resident/", L"/worker/" };

static int scaled(int value) { return MulDiv(value,(int)uiDpi,96); }

typedef struct { wchar_t origin[512]; unsigned generation; } HealthRequest;
typedef struct { unsigned generation; BOOL connected; DWORD error; DWORD status; } HealthResult;

/* Explicitly configured private LAN and loopback endpoints only. Public exposure
 * is outside the distribution's scope. No userinfo, redirects, passwords, query,
 * fragment, arbitrary paths, TLS overrides or certificate bypass are supported. */
static BOOL privateHost(const wchar_t *host) {
    unsigned a,b,c,d; wchar_t tail;
    if (!_wcsicmp(host,L"localhost")) return TRUE;
    if (swscanf(host,L"%u.%u.%u.%u%c",&a,&b,&c,&d,&tail)!=4) return FALSE;
    if (a>255 || b>255 || c>255 || d>255) return FALSE;
    return a==10 || a==127 || (a==172 && b>=16 && b<=31) || (a==192 && b==168);
}

static BOOL parseOrigin(const wchar_t *input, wchar_t *canonical, wchar_t *host, INTERNET_PORT *port) {
    URL_COMPONENTS u={0}; wchar_t hostname[256], user[128], password[128], path[512], extra[512];
    size_t n=wcslen(input);
    if (n<9 || n>=500) return FALSE;
    for (size_t i=0;i<n;i++) if (input[i]<=32 || input[i]==L'\\') return FALSE;
    u.dwStructSize=sizeof(u); u.lpszHostName=hostname; u.dwHostNameLength=256;
    u.lpszUserName=user; u.dwUserNameLength=128; u.lpszPassword=password; u.dwPasswordLength=128;
    u.lpszUrlPath=path; u.dwUrlPathLength=512; u.lpszExtraInfo=extra; u.dwExtraInfoLength=512;
    if (!WinHttpCrackUrl(input,0,0,&u) || u.nScheme!=INTERNET_SCHEME_HTTPS || !u.nPort ||
        u.dwUserNameLength || u.dwPasswordLength || u.dwExtraInfoLength ||
        (u.dwUrlPathLength && wcscmp(path,L"/")) || !privateHost(hostname)) return FALSE;
    wcscpy(host,hostname); *port=u.nPort;
    if (u.nPort==443) swprintf(canonical,512,L"https://%ls",hostname);
    else swprintf(canonical,512,L"https://%ls:%u",hostname,u.nPort);
    return TRUE;
}

static void saveSettings(void) {
    HKEY key;
    if (RegCreateKeyExW(HKEY_CURRENT_USER,REG_PATH,0,NULL,0,KEY_SET_VALUE,NULL,&key,NULL)==ERROR_SUCCESS) {
        DWORD role=(DWORD)SendMessageW(roleCombo,CB_GETCURSEL,0,0);
        RegSetValueExW(key,L"Server",0,REG_SZ,(BYTE*)server,(DWORD)((wcslen(server)+1)*sizeof(wchar_t)));
        RegSetValueExW(key,L"Workspace",0,REG_DWORD,(BYTE*)&role,sizeof(role)); RegCloseKey(key);
    }
}

static DWORD WINAPI healthThread(LPVOID data) {
    HealthRequest *input=data;
    HealthResult *result=calloc(1,sizeof(*result));
    wchar_t canonical[512],host[256]; INTERNET_PORT port;
    HINTERNET session=NULL, connection=NULL, request=NULL;
    if (!result) { free(input); return 0; }
    result->generation=input->generation;
    if (!parseOrigin(input->origin,canonical,host,&port)) goto finish;
    session=WinHttpOpen(L"ReInspect-Desktop/2.0",WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,NULL,NULL,0);
    if (!session) goto fail;
    InterlockedExchangePointer((void *volatile*)&activeSession,session);
    if (InterlockedCompareExchange(&closing,0,0)) goto finish;
    WinHttpSetTimeouts(session,3000,3000,3000,3000);
    connection=WinHttpConnect(session,host,port,0);
    if (!connection) goto fail;
    request=WinHttpOpenRequest(connection,L"GET",L"/api/v1/health",NULL,WINHTTP_NO_REFERER,WINHTTP_DEFAULT_ACCEPT_TYPES,WINHTTP_FLAG_SECURE);
    if (!request) goto fail;
    DWORD redirect=WINHTTP_OPTION_REDIRECT_POLICY_NEVER;
    if (!WinHttpSetOption(request,WINHTTP_OPTION_REDIRECT_POLICY,&redirect,sizeof(redirect))) goto fail;
    if (!WinHttpSendRequest(request,WINHTTP_NO_ADDITIONAL_HEADERS,0,NULL,0,0,0) || !WinHttpReceiveResponse(request,NULL)) goto fail;
    DWORD length=sizeof(result->status);
    if (!WinHttpQueryHeaders(request,WINHTTP_QUERY_STATUS_CODE|WINHTTP_QUERY_FLAG_NUMBER,NULL,&result->status,&length,NULL)) goto fail;
    char body[4097]={0}; DWORD read=0, total=0;
    /* HTTP/TLS bodies can arrive in fragments; bound memory while reading the
     * complete small health response instead of assuming one network chunk. */
    while (total<4096) {
        if (!WinHttpReadData(request,body+total,4096-total,&read)) goto fail;
        if (!read) break;
        total+=read;
    }
    body[total]=0;
    result->connected=result->status==200 && (strstr(body,"\"status\":\"ok\"") || strstr(body,"\"status\": \"ok\""));
    goto finish;
fail:
    result->error=GetLastError();
finish:
    if (request) WinHttpCloseHandle(request);
    if (connection) WinHttpCloseHandle(connection);
    HINTERNET owned=InterlockedExchangePointer((void *volatile*)&activeSession,NULL);
    if (owned) WinHttpCloseHandle(owned);
    free(input);
    if (InterlockedCompareExchange(&closing,0,0) || !PostMessageW(window,WM_HEALTH,0,(LPARAM)result)) free(result);
    return 0;
}

static void checkConnection(void) {
    if (!configured || closing) return;
    if (worker) { if (WaitForSingleObject(worker,0)!=WAIT_OBJECT_0) return; CloseHandle(worker); worker=NULL; }
    HealthRequest *request=calloc(1,sizeof(*request));
    if (!request) return;
    wcscpy(request->origin,server); request->generation=generation;
    if (!connected) SetWindowTextW(statusLabel,L"Connecting securely… Automatic retry is enabled.");
    worker=CreateThread(NULL,0,healthThread,request,0,NULL);
    if (!worker) { free(request); SetWindowTextW(statusLabel,L"Connection check could not start. Select Retry."); }
}

static HWND control(const wchar_t *kind,const wchar_t *text,DWORD style,int x,int y,int w,int h,int id) {
    HWND c=CreateWindowExW(!wcscmp(kind,WC_EDITW)?WS_EX_CLIENTEDGE:0,kind,text,WS_CHILD|WS_VISIBLE|style,scaled(x),scaled(y),scaled(w),scaled(h),window,(HMENU)(INT_PTR)id,GetModuleHandle(NULL),NULL);
    SendMessageW(c,WM_SETFONT,(WPARAM)font,TRUE); return c;
}

static void applyServer(void) {
    wchar_t input[512],host[256],canonical[512]; INTERNET_PORT port;
    GetWindowTextW(serverEdit,input,512);
    if (!parseOrigin(input,canonical,host,&port)) {
        MessageBoxW(window,L"Enter an HTTPS server on your authorized private network, for example https://192.168.1.20:9443. Use the exact certificate hostname or private IP. Paths, credentials and public addresses are not accepted.",L"Check server address",MB_OK|MB_ICONWARNING); return;
    }
    wcscpy(server,canonical); SetWindowTextW(serverEdit,server); configured=TRUE; connected=FALSE; generation++;
    EnableWindow(openButton,FALSE); saveSettings(); checkConnection();
}

static LRESULT CALLBACK windowProc(HWND h,UINT message,WPARAM w,LPARAM l) {
    switch(message) {
    case WM_CREATE: {
        window=h;
        font=CreateFontW(-scaled(16),0,0,0,FW_NORMAL,FALSE,FALSE,FALSE,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH,L"Segoe UI");
        headingFont=CreateFontW(-scaled(29),0,0,0,FW_SEMIBOLD,FALSE,FALSE,FALSE,DEFAULT_CHARSET,OUT_DEFAULT_PRECIS,CLIP_DEFAULT_PRECIS,CLEARTYPE_QUALITY,DEFAULT_PITCH,L"Segoe UI");
        HWND title=control(WC_STATICW,L"ReInspect",0,28,22,520,42,0); SendMessageW(title,WM_SETFONT,(WPARAM)headingFont,TRUE);
        control(WC_STATICW,L"Connect to your property workspace",0,30,72,530,26,0);
        control(WC_STATICW,L"Secure application server",0,30,120,530,24,0);
        serverEdit=control(WC_EDITW,L"",ES_AUTOHSCROLL|WS_TABSTOP,30,149,430,31,ID_SERVER); SendMessageW(serverEdit,EM_SETLIMITTEXT,499,0);
        control(WC_BUTTONW,L"Save",BS_PUSHBUTTON|WS_TABSTOP,474,149,90,32,ID_SAVE);
        control(WC_STATICW,L"Use the verified private LAN address provided by your administrator.",0,30,188,540,38,0);
        control(WC_STATICW,L"Workspace",0,30,238,530,24,0);
        roleCombo=control(WC_COMBOBOXW,L"",CBS_DROPDOWNLIST|WS_VSCROLL|WS_TABSTOP,30,267,534,180,ID_ROLE);
        const wchar_t *roles[]={L"Administrator",L"Manager",L"Resident",L"Worker"};
        for (int i=0;i<4;i++) SendMessageW(roleCombo,CB_ADDSTRING,0,(LPARAM)roles[i]);
        SendMessageW(roleCombo,CB_SETCURSEL,0,0);
        statusLabel=control(WC_STATICW,L"Add your server address to begin.",0,30,319,534,58,0);
        openButton=control(WC_BUTTONW,L"Open workspace",BS_DEFPUSHBUTTON|WS_TABSTOP,30,394,346,42,ID_OPEN);
        control(WC_BUTTONW,L"Retry connection",BS_PUSHBUTTON|WS_TABSTOP,390,394,174,42,ID_RETRY);
        control(WC_STATICW,L"Sign in securely in your browser. Your account determines access.\nClosing this launcher leaves the application server running.",0,30,458,534,52,0);
        EnableWindow(openButton,FALSE);
        HKEY key; DWORD size=sizeof(server),type=0,role=0;
        if (RegOpenKeyExW(HKEY_CURRENT_USER,REG_PATH,0,KEY_QUERY_VALUE,&key)==ERROR_SUCCESS) {
            if (RegQueryValueExW(key,L"Server",NULL,&type,(BYTE*)server,&size)!=ERROR_SUCCESS || type!=REG_SZ || size>sizeof(server) || size<sizeof(wchar_t)) server[0]=0;
            server[511]=0; size=sizeof(role);
            if (RegQueryValueExW(key,L"Workspace",NULL,&type,(BYTE*)&role,&size)==ERROR_SUCCESS && type==REG_DWORD && role<4) SendMessageW(roleCombo,CB_SETCURSEL,role,0);
            RegCloseKey(key);
        }
        wchar_t canonical[512],host[256]; INTERNET_PORT port;
        if (parseOrigin(server,canonical,host,&port)) { wcscpy(server,canonical); configured=TRUE; SetWindowTextW(serverEdit,server); }
        else server[0]=0;
        SetTimer(h,1,15000,NULL); PostMessageW(h,WM_COMMAND,ID_RETRY,0); return 0;
    }
    case WM_COMMAND:
        switch (LOWORD(w)) {
        case ID_SAVE: applyServer(); return 0;
        case ID_RETRY: checkConnection(); return 0;
        case ID_ROLE: if (HIWORD(w)==CBN_SELCHANGE && configured) saveSettings(); return 0;
        case ID_OPEN: {
            if (!connected || !configured) return 0;
            int selected=(int)SendMessageW(roleCombo,CB_GETCURSEL,0,0); if (selected<0 || selected>3) return 0;
            wchar_t target[550]; swprintf(target,550,L"%ls%ls",server,paths[selected]);
            if ((INT_PTR)ShellExecuteW(h,L"open",target,NULL,NULL,SW_SHOWNORMAL)<=32) MessageBoxW(h,L"Windows could not open your default browser. Configure a browser in Windows Settings and retry.",L"Browser unavailable",MB_OK|MB_ICONERROR);
            return 0;
        }} break;
    case WM_TIMER: checkConnection(); return 0;
    case WM_HEALTH: {
        HealthResult *result=(HealthResult*)l;
        if (result->generation==generation) {
            connected=result->connected; EnableWindow(openButton,connected);
            if (connected) SetWindowTextW(statusLabel,L"Connected securely. Select Open workspace to sign in.");
            else if (result->error==ERROR_WINHTTP_SECURE_FAILURE) SetWindowTextW(statusLabel,L"Secure connection failed. Check the server certificate and trusted CA. Automatic retry remains enabled.");
            else SetWindowTextW(statusLabel,L"Application disconnected or unavailable. Check your local network. Reconnecting automatically every 15 seconds.");
        }
        free(result); return 0;
    }
    case WM_CLOSE: {
        InterlockedExchange(&closing,1); KillTimer(h,1);
        HINTERNET session=InterlockedExchangePointer((void *volatile*)&activeSession,NULL);
        if (session) WinHttpCloseHandle(session);
        if (worker) { WaitForSingleObject(worker,4000); CloseHandle(worker); worker=NULL; }
        DestroyWindow(h); return 0;
    }
    case WM_DESTROY: DeleteObject(font); DeleteObject(headingFont); PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h,message,w,l);
}

int WINAPI wWinMain(HINSTANCE instance,HINSTANCE previous,PWSTR command,int show) {
    (void)previous; (void)command;
    mutex=CreateMutexW(NULL,TRUE,L"Local\\ReInspectRemoteDesktop2");
    if (GetLastError()==ERROR_ALREADY_EXISTS) { HWND existing=FindWindowW(APP_CLASS,NULL); if (existing) {ShowWindow(existing,SW_RESTORE); SetForegroundWindow(existing);} if(mutex)CloseHandle(mutex); return 0; }
    SetProcessDPIAware();
    HDC display=GetDC(NULL);
    if (display) { uiDpi=(unsigned)GetDeviceCaps(display,LOGPIXELSX); ReleaseDC(NULL,display); }
    if (uiDpi<72) uiDpi=96;
    /* Scale the entire shell, including fonts and controls, together. On small
     * displays cap the shell to the work area so its bottom actions stay visible. */
    RECT workArea;
    if (SystemParametersInfoW(SPI_GETWORKAREA,0,&workArea,0)) {
        unsigned widthDpi=(unsigned)MulDiv(workArea.right-workArea.left-32,96,620);
        unsigned heightDpi=(unsigned)MulDiv(workArea.bottom-workArea.top-32,96,584);
        if (widthDpi<uiDpi) uiDpi=widthDpi;
        if (heightDpi<uiDpi) uiDpi=heightDpi;
        if (uiDpi<72) uiDpi=72;
    }
    INITCOMMONCONTROLSEX controls={sizeof(controls),ICC_STANDARD_CLASSES}; InitCommonControlsEx(&controls);
    WNDCLASSEXW cls={0}; cls.cbSize=sizeof(cls); cls.lpfnWndProc=windowProc; cls.hInstance=instance; cls.lpszClassName=APP_CLASS;
    cls.hIcon=LoadIconW(instance,MAKEINTRESOURCEW(1)); cls.hIconSm=cls.hIcon; cls.hCursor=LoadCursorW(NULL,IDC_ARROW); cls.hbrBackground=(HBRUSH)(COLOR_WINDOW+1);
    if (!RegisterClassExW(&cls)) return 1;
    RECT rect={0,0,scaled(594),scaled(538)}; AdjustWindowRectEx(&rect,WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX,FALSE,0);
    HWND h=CreateWindowExW(0,APP_CLASS,L"ReInspect",WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX,CW_USEDEFAULT,CW_USEDEFAULT,rect.right-rect.left,rect.bottom-rect.top,NULL,NULL,instance,NULL);
    if (!h) return 1;
    ShowWindow(h,show); UpdateWindow(h); MSG message;
    while (GetMessageW(&message,NULL,0,0)>0) { if(!IsDialogMessageW(h,&message)){TranslateMessage(&message);DispatchMessageW(&message);} }
    if(mutex){ReleaseMutex(mutex);CloseHandle(mutex);} return 0;
}
