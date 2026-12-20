#!/usr/bin/env python3
"""Provision a separate property-scoped administrator through an explicit local CLI.

Never run at application startup. Password comes from getpass or --password-stdin;
no default account/password is shipped. Existing roles cannot be converted.
"""
import argparse, getpass, json, os, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from sqlalchemy import select, delete
from app.db import SessionLocal, RUNTIME, now, uid
from app.models import User, Role, Membership, Property, Session
from app.security import hash_password
from app.services import audit


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--property-id', required=True)
    parser.add_argument('--username', default='admin')
    parser.add_argument('--name', default='Administrator')
    parser.add_argument('--password-stdin', action='store_true')
    args=parser.parse_args()
    if not os.environ.get('REINSPECT_RUNTIME'):
        parser.error('Select REINSPECT_RUNTIME explicitly; implicit workspaces are refused.')
    username=args.username.strip().lower()
    if not re.fullmatch(r'[a-z][a-z0-9_.-]{2,79}',username):parser.error('Use a 3–80 character username beginning with a letter.')
    if not args.name.strip() or len(args.name)>100:parser.error('Provide a name of at most 100 characters.')
    password=sys.stdin.readline().rstrip('\r\n') if args.password_stdin else getpass.getpass('Administrator password: ')
    if not password or len(password)>200:parser.error('A password of 1–200 characters is required.')
    with SessionLocal() as db:
        if not db.get(Property,args.property_id):parser.error('The selected property does not exist.')
        if not db.get(Role,'admin'):db.add(Role(id='admin',name='Administrator'));db.flush()
        user=db.scalar(select(User).where((User.username==username)|(User.email==username)|(User.mobile==username)))
        if user and user.role!='admin':parser.error('Identity is already assigned to another role. Existing roles are never converted.')
        if user and not user.active:parser.error('Existing inactive administrator must be reviewed separately.')
        created=user is None
        if created:
            user=User(id=uid('ADMIN-'),username=username,name=args.name.strip(),password_hash=hash_password(password),role='admin',active=True)
            db.add(user);db.flush()
        else:
            user.password_hash=hash_password(password)
            db.execute(delete(Session).where(Session.user_id==user.id))
        membership=db.scalar(select(Membership).where(Membership.user_id==user.id,Membership.property_id==args.property_id))
        if not membership:
            db.add(Membership(user_id=user.id,property_id=args.property_id,state='active',membership_type='administrator',access_policy='approval_required',approved_by=user.id,approved_at=now()))
        elif membership.state!='active':parser.error('Existing nonactive administrator membership must be reviewed separately.')
        audit(db,args.property_id,user.id,'admin.provisioned' if created else 'admin.credentials_rotated',user.id,{'username':username,'source':'explicit_local_cli','role_converted':False})
        db.commit()
    print(json.dumps({'username':username,'role':'admin','property_id':args.property_id,'created':created,'physical_dispatch_enabled':False}))

if __name__=='__main__':main()
