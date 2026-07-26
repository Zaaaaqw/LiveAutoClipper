from license_core import generate_license_key


note = input("备注（可直接回车跳过）: ").strip()
print()
print("一次性授权密钥:")
print(generate_license_key(note=note))
print()
print("提示：离线版密钥会在用户本机记录为已使用。")
input("\n按回车退出...")
