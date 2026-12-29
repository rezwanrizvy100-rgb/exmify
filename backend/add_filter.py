path = "core/views.py"
code = open(path, encoding="utf-8").read()

helper = """GROUP_SUBJECTS = {
    'science': ('Physics', 'Chemistry', 'Biology', 'Higher Math'),
    'commerce': ('Accounting', 'Business Organisation', 'Finance', 'Production Management'),
    'arts': ('Civics', 'Logic', 'Sociology', 'Social Work', 'Islamic', 'History', 'Geography', 'Psychology'),
}


def hidden_for(student, subject):
    if student.is_staff or not student.group:
        return False
    return any(subject.startswith(names) for group, names in GROUP_SUBJECTS.items() if group != student.group)


"""
start = "@api_view(['GET'])\ndef exam_list"
loop = "    for exam in Exam.objects.filter(is_published=True).select_related('subject'):\n"

if "def hidden_for" in code:
    print("Already added")
elif start in code and loop in code:
    code = code.replace(start, helper + start)
    code = code.replace(loop, loop + "        if hidden_for(request.user, exam.subject.name):\n            continue\n")
    open(path, "w", encoding="utf-8").write(code)
    print("Filter added")
else:
    print("Nothing changed")
