import argparse

from license_core import create_key_pair, generate_license_key, private_key_path, validate_license_key


def main():
    parser = argparse.ArgumentParser(description="Generate one activation key.")
    parser.add_argument(
        "--expires",
        default="never",
        help="UTC ISO date, for example 2027-01-01T00:00:00, or never.",
    )
    parser.add_argument("--note", default="", help="Optional note.")
    parser.add_argument(
        "--init-keys",
        action="store_true",
        help="Create a new Ed25519 private key and print the public key to embed in license_core.py.",
    )
    args = parser.parse_args()
    if args.init_keys:
        print(create_key_pair(private_key_path()))
        return
    try:
        key = generate_license_key(args.expires, args.note)
    except RuntimeError as exc:
        raise SystemExit(str(exc))
    ok, message = validate_license_key(key, check_used=False)
    if not ok:
        raise SystemExit(f"{message}（私钥与 license_core.py 内置公钥不匹配？）")
    print(key)


if __name__ == "__main__":
    main()
