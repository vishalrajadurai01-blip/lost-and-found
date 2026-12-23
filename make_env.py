import pathlib, secrets
p = pathlib.Path(__file__).with_name(".env")
if p.exists():
    print(".env already exists, nothing changed")
else:
    code = input("Make up an admin code: ").strip()
    p.write_text(f"SECRET_KEY={secrets.token_hex(32)}\nADMIN_CODE={code}\nCOOKIE_SECURE=0\n")
    print(".env created")
