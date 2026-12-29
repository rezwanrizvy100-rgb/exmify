from django.db import connection
from core.models import Subject

papers = {
    "Bangla": 101, "English": 107, "Physics": 174, "Chemistry": 176,
    "Biology": 178, "Higher Math": 265, "Accounting": 253,
    "Business Organisation and Management": 277,
    "Finance, Banking and Insurance": 292,
    "Production Management and Marketing": 286, "Economics": 109,
    "Civics and Good Governance": 269, "Logic": 121, "Sociology": 117,
    "Social Work": 271, "Islamic History and Culture": 267,
    "History": 304, "Islamic Studies": 249, "Geography": 125,
    "Psychology": 123, "Statistics": 129, "Home Science": 273,
    "Agriculture Studies": 239,
}

rows = {"ICT": "275"}
for subject, code in papers.items():
    rows[subject + " 1st Paper"] = str(code)
    rows[subject + " 2nd Paper"] = str(code + 1)

fields = [f.name for f in Subject._meta.fields]
print("Database:", connection.vendor, connection.settings_dict["HOST"])

if connection.vendor != "postgresql":
    print("Nothing added: not connected to PostgreSQL.")
elif "name" not in fields or "code" not in fields:
    print("Nothing added. Subject fields are:", fields)
else:
    for name, code in rows.items():
        Subject.objects.update_or_create(name=name, defaults={"code": code})
    print("Done. Total subjects:", Subject.objects.count())
