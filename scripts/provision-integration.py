#!/usr/bin/env python3
"""Explicit local operator provisioning; no hardware or network operations."""
import argparse
import getpass
import re
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from sqlalchemy import select, delete
from app.db import SessionLocal, uid, now
from app.models import User, Role, Property, Membership, Session
from app.security import hash_password
from app.services import audit

def provision(db,property_id,username,password,rotate=False):
    username=username.strip().lower()
    if not re.fullmatch(r'[a-z][a-z0-9_.-]{2,79}',username):
        raise ValueError('Use a 3–80 character service username starting with a letter and containing letters, digits, periods, underscores or hyphens')
    if not 12<=len(password)<=200:raise ValueError('Use a private service password of 12–200 characters')
    if not db.get(Property,property_id):raise ValueError('The selected property is not registered in this database')
    user=db.scalar(select(User).where(User.username==username))
    if user:
        if user.role!='integration':raise ValueError('This username belongs to another role; no account was changed')
        if not rotate:raise ValueError('This integration username exists; use --rotate-password explicitly')
        if not user.active:raise ValueError('This integration account is inactive; review its suspension before changing access')
        member=db.scalar(select(Membership).where(Membership.user_id==user.id,Membership.property_id==property_id))
        if not member or member.state!='active' or (member.expires_at and member.expires_at<=now()):raise ValueError('Rotation requires an existing active, unexpired membership and does not grant a new property')
        user.password_hash=hash_password(password)
        db.execute(delete(Session).where(Session.user_id==user.id))
        action='integration.credentials_rotated'
    else:
        if rotate:raise ValueError('No matching integration account exists to rotate')
        if not db.get(Role,'integration'):db.add(Role(id='integration',name='Integration'));db.flush()
        user=User(id=uid('SERVICE-'),username=username,name='Device health publisher',role='integration',password_hash=hash_password(password),active=True)
        db.add(user);db.flush()
        db.add(Membership(user_id=user.id,property_id=property_id,state='active'))
        action='integration.provisioned'
    audit(db,property_id,None,action,user.id,{'username':username,'source':'local_operator_cli'})
    db.flush()
    return user.id

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--property-id',required=True)
    parser.add_argument('--username',required=True)
    parser.add_argument('--rotate-password',action='store_true')
    args=parser.parse_args()
    password=getpass.getpass('Private integration password: ')
    if password!=getpass.getpass('Confirm private integration password: '):raise SystemExit('Passwords do not match; no records changed')
    try:
        with SessionLocal() as db:
            identity=provision(db,args.property_id,args.username,password,args.rotate_password)
            db.commit()
    except ValueError as error:raise SystemExit(str(error)) from None
    print('Integration identity ready: '+identity+'; property: '+args.property_id)
    print('Credentials were not written to a file. Keep the password in the authorized publisher configuration.')

if __name__=='__main__':main()
