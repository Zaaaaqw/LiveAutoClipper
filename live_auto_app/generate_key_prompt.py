from license_core import generate_license_key, private_key_path, validate_license_key


note = input("备注（可直接回车跳过）: ").strip()
print()
try:
    key = generate_license_key(note=note)
    ok, message = validate_license_key(key, check_used=False)
    if not ok:
        raise RuntimeError(f"{message}（私钥与软件内置公钥不匹配）")
except RuntimeError as exc:
    print(f"生成失败：{exc}")
    print(f"请把 license_private_key.pem 放在：{private_key_path().parent}")
else:
    print("一次性授权密钥:")
    print(key)
    print()
    print("提示：离线版密钥会在用户本机记录为已使用。")
input("\n按回车退出...")
