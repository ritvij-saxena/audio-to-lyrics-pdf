import sys

from pipeline import run_pipeline


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: main.py <url>", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1]

    try:
        pdf_path = run_pipeline(url)
        print(f"Done: {pdf_path}")
    except ValueError as e:
        # No plugin matched the URL
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
