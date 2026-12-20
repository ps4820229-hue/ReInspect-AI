import ai.reinspect.mobile.ConnectionAddress;
public final class ConnectionAddressTest {
 public static void main(String[] args){
  String[][] valid={{"https://192.168.1.8:9444/","https://192.168.1.8:9444"},{"  https://application.example  ","https://application.example"},{"HTTPS://APP.EXAMPLE:443","https://app.example:443"},{"https://[fd00::9]:9444","https://[fd00::9]:9444"}};
  String[] invalid={"http://192.168.1.8","https://localhost","https://127.0.0.1:9444","https://[::1]","https://[0:0:0:0:0:0:0:1]","https://2130706433","https://0.0.0.0","https://user:password@server","https://server/path","https://server?token=secret","https://server#token","https://server:0","https://server:65536","file:///private","javascript:alert(1)","https://server/../api","https://"};int n=0;
  for(String[] pair:valid){if(!ConnectionAddress.normalize(pair[0]).equals(pair[1]))throw new AssertionError("Unexpected canonical origin");n++;}
  for(String value:invalid){try{ConnectionAddress.normalize(value);throw new AssertionError("Unsafe address accepted");}catch(IllegalArgumentException expected){n++;}}
  System.out.println("PASS: "+n+" HTTPS origin validation cases");
 }
}
