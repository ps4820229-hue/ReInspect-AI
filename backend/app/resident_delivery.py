"""Optional contact delivery. Disabled unless SMTP is explicitly configured.

No SMS provider is claimed. Tests inject a fake sender outside production startup;
there is no development OTP endpoint or universal bypass in the application.
"""
import os,smtplib,ssl
from email.message import EmailMessage
from fastapi import HTTPException

def capabilities():
 return {'email':bool(os.environ.get('REINSPECT_SMTP_HOST') and os.environ.get('REINSPECT_SMTP_FROM')),
         'sms':False,'manual_contact_verification':True}

def send_code(contact,kind,code,purpose):
 if kind!='email' or not capabilities()['email']:
  raise HTTPException(503,'Contact-code delivery is not configured. Ask your property manager to verify your contact independently before approval.')
 try:
  message=EmailMessage();message['Subject']='ReInspect contact verification' if purpose=='invitation' else 'ReInspect account recovery'
  message['From']=os.environ['REINSPECT_SMTP_FROM'];message['To']=contact
  message.set_content('Your ReInspect verification code is '+code+'. It expires in 10 minutes. If you did not request this, ignore this message. Never share the code with anyone.')
  host=os.environ['REINSPECT_SMTP_HOST'];context=ssl.create_default_context()
  port=int(os.environ.get('REINSPECT_SMTP_PORT','465'))
  if not 1<=port<=65535:raise ValueError('Invalid SMTP port')
  if port==465:
   smtp=smtplib.SMTP_SSL(host,port,timeout=8,context=context)
  else:
   smtp=smtplib.SMTP(host,port,timeout=8);smtp.starttls(context=context)
  with smtp:
   if os.environ.get('REINSPECT_SMTP_USER'):smtp.login(os.environ['REINSPECT_SMTP_USER'],os.environ.get('REINSPECT_SMTP_PASSWORD',''))
   smtp.send_message(message)
 except (OSError,smtplib.SMTPException,ValueError):
  # Never include transport exceptions which may contain credentials or codes.
  raise HTTPException(503,'The verification message could not be sent. Try later or contact property management.')
