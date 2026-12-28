from pathlib import Path
from secrets import token_hex


def main():
    target = Path(".env.week3")
    if target.exists():
        print(".env.week3 already exists; left unchanged.")
        return
    content = Path(".env.example").read_text()
    content = content.replace("replace-this-with-a-random-secret-of-at-least-32-characters", token_hex(32))
    content = content.replace("MYSQL_PASSWORD=\n", f"MYSQL_PASSWORD={token_hex(24)}\n")
    content = content.replace("MYSQL_ROOT_PASSWORD=\n", f"MYSQL_ROOT_PASSWORD={token_hex(24)}\n")
    with target.open("x", encoding="utf-8") as stream:
        stream.write(content)
    print("Created ignored .env.week3 with generated local secrets.")


if __name__ == "__main__":
    main()
