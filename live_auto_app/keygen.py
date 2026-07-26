import argparse

from license_core import generate_license_key, validate_license_key


def main():
    parser = argparse.ArgumentParser(description="Generate one activation key.")
    parser.add_argument(
        "--expires",
        default="never",
        help="UTC ISO date, for example 2027-01-01T00:00:00, or never.",
    )
    parser.add_argument("--note", default="", help="Optional note.")
    args = parser.parse_args()
    key = generate_license_key(args.expires, args.note)
    ok, message = validate_license_key(key, check_used=False)
    if not ok:
        raise SystemExit(message)
    print(key)


if __name__ == "__main__":
    main()
