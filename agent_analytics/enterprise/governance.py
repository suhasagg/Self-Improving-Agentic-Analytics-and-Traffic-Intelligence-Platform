"""JWT validation against operator-supplied issuer keys and explicit principal ACL."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import re
import sqlite3
import time
import jwt

TENANT = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}\Z")
@dataclass(frozen=True)
class Principal:
    subject: str
    tenant: str
    role: str

class Access:
    def __init__(self, config: dict):
        self.issuer=config["issuer"]
        self.audience=config["audience"]
        self.acl=config["principals"]
        if not self.issuer.startswith("https://") or not self.audience:
            raise ValueError("configure an HTTPS issuer and audience")
        self.keys={}
        for key in config["jwks"]["keys"]:
            if key.get("kty")=="RSA" and key.get("use","sig")=="sig":
                self.keys[key["kid"]]=jwt.PyJWK.from_dict(key,algorithm="RS256").key
        if not self.keys: raise ValueError("no RSA verification keys")
    def authorize(self, auth: str, tenant: str, roles: set[str]) -> Principal:
        if not TENANT.fullmatch(tenant) or not auth.startswith("Bearer "):
            raise PermissionError("invalid credentials")
        token=auth[7:]
        if len(token)>8192: raise PermissionError("invalid credentials")
        try:
            header=jwt.get_unverified_header(token)
            if header.get("alg")!="RS256": raise ValueError("algorithm")
            claims=jwt.decode(token,self.keys[header["kid"]],algorithms=["RS256"],
                              issuer=self.issuer,audience=self.audience,
                              options={"require":["exp","iat","sub","iss","aud"]},leeway=15)
            sub=claims["sub"];role=self.acl.get(sub,{}).get(tenant)
            if role not in roles: raise ValueError("role")
            return Principal(sub,tenant,role)
        except (jwt.PyJWTError,KeyError,TypeError,ValueError) as e:
            raise PermissionError("invalid credentials or access denied") from e

class Audit:
    def __init__(self,path:Path,postgres_dsn:str|None=None):
        self.path=path;self.dsn=postgres_dsn
    def record(self,principal:Principal,action:str):
        subject=hashlib.sha256(principal.subject.encode()).hexdigest()
        fields=(int(time.time()),subject,principal.tenant,principal.role,action)
        if self.dsn:
            import psycopg
            with psycopg.connect(self.dsn,connect_timeout=5) as db:
                db.execute("INSERT INTO analytics_audit(ts, subject_hash, tenant, role, action) VALUES (%s,%s,%s,%s,%s)",fields)
        else:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with sqlite3.connect(self.path,timeout=10) as db:
                db.execute("CREATE TABLE IF NOT EXISTS analytics_audit(ts INTEGER,subject_hash TEXT,tenant TEXT,role TEXT,action TEXT)")
                db.execute("INSERT INTO analytics_audit VALUES(?,?,?,?,?)",fields)
