import pathlib
import argparse
import os

from jinja2 import Environment, FileSystemLoader
from models import get_chats
from parser import import_signal_jsonl

def sanitize(path):
    for c in ['/', ' ']:
        path = path.replace(c, '')
    return path

def main():
    parser = argparse.ArgumentParser(description="Signal Export Renderer")
    parser.add_argument("path", type=str, help="Path for jsonl export file")
    parser.add_argument("-d", "--destination", default="exported", help="Path for exported chats")
    args = parser.parse_args()
     
    if not os.path.isfile(args.path):
        raise "invalid jsonl file"

    import_signal_jsonl(args.path)

    env = Environment(loader=FileSystemLoader('.'))
    template = env.get_template('template.html')
    pathlib.Path(args.destination).mkdir(parents=True, exist_ok=True)
    for chat in get_chats():
        name = chat.recipient.name
        with open(f"{args.destination}/{sanitize(name)}.html", "w", encoding="utf-8") as f:
            f.write(template.render(name=name, messages=chat.messages))

if __name__ == '__main__':
    main()
