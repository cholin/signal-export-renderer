import os
import json
import base64
import hashlib
import pathlib

from models import get_db, get_chats, Chat, Contact, Group, Recipient, Message, Attachment, Reaction
from datetime import datetime

def import_signal_jsonl(jsonl_file):
    # create a mapping of attachment files to their plaintext hashes
    # to be able to link attachments in our export
    files = {}
    for root, _, entries in os.walk(f"{os.path.dirname(jsonl_file)}/files"):
        for file in entries:
            path = os.path.join(root, file)
            try:
                with open(path, "rb") as f:
                    hash_hex = hashlib.sha256(f.read()).hexdigest()
                    files[hash_hex] = path
            except (PermissionError, FileNotFoundError):
                continue

    with get_db() as session:
        print(f"Reading {jsonl_file}...")
        messages = 0
        with open(jsonl_file, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    if 'recipient' in data:
                        recipient = data['recipient']
                        id_ = int(recipient['id'])
                        if 'self' in recipient:
                            session.add(Contact(name="me", is_self=True))

                        elif 'contact' in recipient:
                            contact = recipient['contact']
                            names = [v for k,v in contact.items() if k.endswith("Name") and v]
                            if len(names) > 0:
                                name = ' '.join(names)
                            elif 'e164' in contact:
                                name = f"+{contact['e164']}"
                            elif 'identityKey' in contact:
                                name = contact['identityKey']
                            else:
                                name = f"unknown-{id_}"

                            c = Contact(id=id_, name=name)
                            if 'aci' in contact:
                                c.aci = contact['aci']

                            session.add(c)

                        elif 'group' in recipient:
                            group = recipient['group']
                            if 'snapshot' in group:
                                snapshot = group['snapshot']
                                name = snapshot['title']['title']
                                members = [m['userId'] for m in snapshot['members']] if 'members' in snapshot else []
                                contacts = list(filter(None, [session.query(Contact).filter_by(aci=aci).first() for aci in members]))
                                session.add(Group(id=id_, name=name, members=contacts))

                    if 'chat' in data:
                        chat = data['chat']
                        recipient = session.get(Recipient, int(chat['recipientId']))
                        session.merge(Chat(id=chat['id'], recipient = recipient))

                    if 'chatItem' in data:
                        item = data['chatItem']

                        chat = session.get(Chat, int(item['chatId']))
                        author = session.get(Contact, int(item['authorId']))

                        timestamp_ms = int(item["dateSent"])
                        timestamp_s = timestamp_ms / 1000
                        date = datetime.fromtimestamp(timestamp_s)

                        outgoing='outgoing' in item

                        msg = Message(author=author, chat=chat, date=date, outgoing=outgoing)

                        if 'standardMessage' in item:
                            raw = item['standardMessage']
                            if 'text' in raw:
                                msg.text =  raw['text']['body']

                            if 'attachments' in raw:
                                for attachment in raw['attachments']:
                                    locator =  attachment['pointer']['locatorInfo']
                                    if 'plaintextHash' in locator:
                                        hash_b64 = locator['plaintextHash']
                                        hash_hex = base64.b64decode(hash_b64).hex()
                                        a = Attachment(mime=attachment['pointer']['contentType'], path=files[hash_hex])
                                        msg.attachments.append(a)

                            if 'reactions' in raw:
                                for reaction in raw['reactions']:
                                    reaction_author = session.get(Contact, int(reaction['authorId']))
                                    r = Reaction(emoji=reaction['emoji'], author=reaction_author)
                                    msg.reactions.append(r)

                            session.add(msg)
                            messages += 1

                    session.commit()

                except json.JSONDecodeError:
                    print(f"Skipping malformed line {line_num}")

        print(f"Imported {messages} messages.")
