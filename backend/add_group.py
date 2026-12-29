def patch(path, marker, anchor, new):
    code = open(path, encoding="utf-8").read()
    if marker in code:
        print("Already done:", path)
    elif anchor in code:
        open(path, "w", encoding="utf-8").write(code.replace(anchor, new, 1))
        print("Updated:", path)
    else:
        print("NOT changed:", path)

anchor = 'maxlength="120" required>'
patch("../profile.html", 'id="group"', anchor, anchor + """
        <label for="group">Group</label>
        <select id="group" name="group">
          <option value="">Not selected</option>
          <option value="science">Science</option>
          <option value="arts">Arts</option>
          <option value="commerce">Commerce</option>
        </select>""")

anchor = "$('full_name').value = student.full_name;"
patch("../js/profile.js", "$('group').value", anchor, anchor + "\n  $('group').value = student.group;")

anchor = "    student.save(update_fields=['photo'])"
patch("core/views.py", "student.photo = output.getvalue()", anchor, "    student.photo = output.getvalue()\n" + anchor)
