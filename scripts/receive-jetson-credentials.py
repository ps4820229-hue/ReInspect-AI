#!/usr/bin/env python3
"""On the Jetson, decrypt its separately delivered age envelope into a private file."""
import argparse,json,os,secrets,stat,subprocess
from pathlib import Path


def absolute_path(value):
    path=Path(value).expanduser()
    if '..' in path.parts:raise ValueError('Parent path traversal is not accepted')
    return path if path.is_absolute() else Path.cwd()/path


def directory_fd(path,create=False,private_ancestors=False):
    """Walk with no symlinks; hold directory descriptors across later operations."""
    flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
    descriptor=os.open('/',flags)
    try:
        for part in path.parts[1:]:
            try:child=os.open(part,flags,dir_fd=descriptor)
            except FileNotFoundError:
                if not create:raise
                try:os.mkdir(part,mode=0o700,dir_fd=descriptor)
                except FileExistsError:pass
                child=os.open(part,flags,dir_fd=descriptor)
            os.close(descriptor);descriptor=child
            metadata=os.fstat(descriptor)
            if private_ancestors and metadata.st_mode&0o022:
                # A trusted sticky directory such as /tmp prevents other users
                # from renaming this user's private child. Other writable
                # ancestors cannot protect pathname ownership during setup.
                if not (metadata.st_mode&stat.S_ISVTX and metadata.st_uid in (0,os.geteuid())):
                    raise ValueError('Private paths require protected parent directories')
        return descriptor
    except BaseException:
        os.close(descriptor);raise


def regular_fd(path,private=False):
    parent=directory_fd(path.parent,private_ancestors=private)
    try:
        # O_NONBLOCK lets validation reject a FIFO without hanging on open.
        descriptor=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK,dir_fd=parent)
    finally:os.close(parent)
    metadata=os.fstat(descriptor)
    if not stat.S_ISREG(metadata.st_mode) or (private and (metadata.st_uid!=os.geteuid() or stat.S_IMODE(metadata.st_mode)!=0o600)):
        os.close(descriptor)
        raise ValueError('A regular owned private mode-600 identity is required' if private else 'A regular encrypted envelope is required')
    return descriptor


def receive(encrypted,identity,output):
    identity=absolute_path(identity);output=absolute_path(output);encrypted=absolute_path(encrypted)
    descriptors=[];destination=None;temporary=None
    try:
        identity_fd=regular_fd(identity,private=True);descriptors.append(identity_fd)
        envelope_fd=regular_fd(encrypted);descriptors.append(envelope_fd)
        if os.fstat(envelope_fd).st_size>1024*1024:raise ValueError('Credential envelope is too large')
        # Snapshot bounded ciphertext so changing/growing its public transport
        # file cannot redirect input or create an unbounded plaintext temp file.
        ciphertext=os.read(envelope_fd,1024*1024+1)
        if len(ciphertext)>1024*1024:raise ValueError('Credential envelope is too large')
        destination=directory_fd(output.parent,create=True,private_ancestors=True)
        metadata=os.fstat(destination)
        if metadata.st_uid!=os.geteuid() or stat.S_IMODE(metadata.st_mode)!=0o700:
            raise ValueError('Destination directory must be owned and private mode 700')
        try:os.stat(output.name,dir_fd=destination,follow_symlinks=False)
        except FileNotFoundError:pass
        else:raise ValueError('Output already exists; no credentials overwritten')
        candidate='.reinspect-receive-'+secrets.token_hex(16)
        handle=os.open(candidate,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600,dir_fd=destination)
        temporary=candidate
        descriptors.append(handle)
        # Linux/Jetson age opens the already-validated identity descriptor. Neither
        # identity path replacement nor a changed destination path can redirect
        # the operation. No key or credential bytes enter process arguments,
        # the environment, stdout or stderr. The real age implementation still
        # performs all cryptographic processing.
        subprocess.run(['age','--decrypt','--identity','/proc/self/fd/'+str(identity_fd)],input=ciphertext,
            check=True,stdout=handle,stderr=subprocess.DEVNULL,pass_fds=(identity_fd,),timeout=30)
        os.lseek(handle,0,os.SEEK_SET)
        raw=os.read(handle,16385)
        if len(raw)>16384:raise ValueError('Credential payload is too large')
        data=json.loads(raw)
        if (not isinstance(data,dict) or set(data)!={'username','password','api_origin','property_id','integration_user_id'} or
            not all(isinstance(value,str) and value for value in data.values()) or
            data['api_origin']!='https://localhost:19443'):
            raise ValueError('Unexpected integration credential envelope; no destination installed')
        os.fchmod(handle,0o600);os.fsync(handle)
        os.link(temporary,output.name,src_dir_fd=destination,dst_dir_fd=destination,follow_symlinks=False)
        os.fsync(destination)  # Atomic fail-if-present; never replace credentials.
    finally:
        if destination is not None:
            if temporary is not None:
                try:os.unlink(temporary,dir_fd=destination)
                except FileNotFoundError:pass
            os.close(destination)
        for descriptor in reversed(descriptors):os.close(descriptor)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--envelope',type=Path,required=True);parser.add_argument('--identity',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    try:receive(args.envelope,args.identity,args.output)
    except (ValueError,OSError,subprocess.SubprocessError):
        print('Credential delivery failed or an existing/private-path check was not met. No destination overwritten.');return 1
    print('Dedicated integration credentials installed in the selected private file. Values were not printed.');return 0

if __name__=='__main__':raise SystemExit(main())
