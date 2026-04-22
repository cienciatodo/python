import argparse
import csv
import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import List, Optional


# =========================
# Exceptions
# =========================
class ValidationError(Exception):
    pass


# =========================
# Value Objects
# =========================
class Phone:
    def __init__(self, value: str):
        if not re.fullmatch(r"\+?\d[\d\s\-]{7,15}\d", value):
            raise ValidationError(f"Invalid phone format: {value}")
        self.value = value

    def __str__(self):
        return self.value


class Email:
    def __init__(self, value: str):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-zA-Z0-9]+", value):
            raise ValidationError(f"Invalid email format: {value}")
        self.value = value

    def __str__(self):
        return self.value


# =========================
# Domain Model
# =========================
@dataclass
class Contact:
    first_name: str
    last_name: str
    phone: Phone
    email: Email
    phone_type: str = "mobile"
    tags: List[str] = None

    def __post_init__(self):
        self.tags = self.tags or []


# =========================
# Context Manager (CSV)
# =========================
class CSVContextManager:
    def __init__(self, filepath, mode="r"):
        self.filepath = filepath
        self.mode = mode
        self.file = None

    def __enter__(self):
        print("Файл открыт")
        self.file = open(self.filepath, self.mode, newline="", encoding="utf-8")
        return self.file

    def __exit__(self, exc_type, exc_val, exc_tb):
        print("Файл закрыт")
        if self.file:
            self.file.close()


# =========================
# Storage Layer (Abstract)
# =========================
class BaseStorage(ABC):
    @abstractmethod
    def load(self) -> List[Contact]:
        pass

    @abstractmethod
    def save(self, contacts: List[Contact]):
        pass


# =========================
# CSV Storage
# =========================
class CSVStorage(BaseStorage):
    def __init__(self, filepath):
        self.filepath = filepath

    def load(self) -> List[Contact]:
        contacts = []
        try:
            with CSVContextManager(self.filepath, "r") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    contacts.append(
                        Contact(
                            first_name=row["first_name"],
                            last_name=row["last_name"],
                            phone=Phone(row["phone"]),
                            phone_type=row.get("phone_type", "mobile"),
                            email=Email(row["email"]),
                            tags=row["tags"].split(",") if row["tags"] else [],
                        )
                    )
        except FileNotFoundError:
            pass
        return contacts

    def save(self, contacts: List[Contact]):
        with CSVContextManager(self.filepath, "w") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "first_name",
                    "last_name",
                    "phone",
                    "phone_type",
                    "email",
                    "tags",
                ],
            )
            writer.writeheader()
            for c in contacts:
                writer.writerow(
                    {
                        "first_name": c.first_name,
                        "last_name": c.last_name,
                        "phone": str(c.phone),
                        "phone_type": c.phone_type,
                        "email": str(c.email),
                        "tags": ",".join(c.tags),
                    }
                )


# =========================
# JSON Storage
# =========================
class JSONStorage(BaseStorage):
    def __init__(self, filepath):
        self.filepath = filepath

    def load(self) -> List[Contact]:
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                return [
                    Contact(
                        first_name=i["first_name"],
                        last_name=i["last_name"],
                        phone=Phone(i["phone"]),
                        phone_type=i.get("phone_type", "mobile"),
                        email=Email(i["email"]),
                        tags=i.get("tags", []),
                    )
                    for i in data
                ]
        except FileNotFoundError:
            return []

    def save(self, contacts: List[Contact]):
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump([self._to_dict(c) for c in contacts], f, ensure_ascii=False, indent=2)

    def _to_dict(self, c: Contact):
        return {
            "first_name": c.first_name,
            "last_name": c.last_name,
            "phone": str(c.phone),
            "phone_type": c.phone_type,
            "email": str(c.email),
            "tags": c.tags,
        }


# =========================
# Repository (CRUD + filters)
# =========================
class ContactRepository:
    def __init__(self, storage: BaseStorage):
        self.storage = storage
        self.contacts = self.storage.load()

    def add(self, contact: Contact):
        self.contacts.append(contact)
        self.storage.save(self.contacts)

    def delete(self, email: str):
        self.contacts = [c for c in self.contacts if str(c.email) != email]
        self.storage.save(self.contacts)

    def update(self, email: str, **updates):
        for c in self.contacts:
            if str(c.email) == email:
                c.first_name = updates.get("first_name", c.first_name)
                c.last_name = updates.get("last_name", c.last_name)
                c.phone = Phone(updates.get("phone", str(c.phone)))
                c.email = Email(updates.get("email", str(c.email)))
                c.tags = updates.get("tags", c.tags)
        self.storage.save(self.contacts)

    def get_by_filter(self, **filters):
        result = self.contacts

        if "tag" in filters:
            result = [c for c in result if filters["tag"] in c.tags]

        if "last_name" in filters:
            result = [c for c in result if c.last_name == filters["last_name"]]

        return result

    def list_all(self):
        return self.contacts


# =========================
# CLI
# =========================
def get_storage(type_: str, path: str):
    if type_ == "json":
        return JSONStorage(path)
    return CSVStorage(path)


def parse_tags(tags):
    return tags.split(",") if tags else []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--storage", default="csv")
    parser.add_argument("--file", default="contacts.csv")

    subparsers = parser.add_subparsers(dest="command")

    # ADD
    add = subparsers.add_parser("add")
    add.add_argument("--first")
    add.add_argument("--last")
    add.add_argument("--phone")
    add.add_argument("--email")
    add.add_argument("--tag", action="append")

    # DELETE
    delete = subparsers.add_parser("delete")
    delete.add_argument("--email")

    # LIST
    subparsers.add_parser("list")

    # FILTER
    filt = subparsers.add_parser("filter")
    filt.add_argument("--tag")
    filt.add_argument("--last")

    # EXPORT
    export = subparsers.add_parser("export")
    export.add_argument("--output")

    args = parser.parse_args()

    storage = get_storage(args.storage, args.file)
    repo = ContactRepository(storage)

    if args.command == "add":
        contact = Contact(
            first_name=args.first,
            last_name=args.last,
            phone=Phone(args.phone),
            email=Email(args.email),
            tags=args.tag or [],
        )
        repo.add(contact)
        print("Contact added")

    elif args.command == "delete":
        repo.delete(args.email)
        print("Deleted")

    elif args.command == "list":
        for c in repo.list_all():
            print(asdict(c))

    elif args.command == "filter":
        result = repo.get_by_filter(tag=args.tag, last_name=args.last)
        for c in result:
            print(asdict(c))

    elif args.command == "export":
        out = CSVStorage(args.output)
        out.save(repo.list_all())
        print("Exported")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()












    