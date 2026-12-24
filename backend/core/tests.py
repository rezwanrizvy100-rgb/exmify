import io
from datetime import timedelta

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APITestCase

from .models import AnswerPhoto, Attempt, Exam, Option, PaperPage, Question, Student, Subject
from .papers import image_to_jpeg, paper_pages


class ExamFlowTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.student = Student.objects.create_user('S1', 'pass-for-tests', full_name='One')
        subject = Subject.objects.create(code='physics-1', name='Physics 1st Paper')
        now = timezone.now()
        self.exam = Exam.objects.create(
            title='Weekly 1', subject=subject, opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(hours=1), duration_minutes=20,
            question_count=2, is_published=True)
        for n in range(3):
            question = Question.objects.create(subject=subject, text=f'Q{n}')
            Option.objects.create(question=question, text='right', is_correct=True)
            Option.objects.create(question=question, text='wrong')
            self.exam.question_pool.add(question)
        self.client.force_authenticate(self.student)

    def start(self):
        return self.client.post(f'/api/exams/{self.exam.id}/start/')

    def correct(self, question):
        return Option.objects.get(question_id=question['id'], is_correct=True).id

    def post(self, paper, action, answers):
        return self.client.post(
            f"/api/attempts/{paper['attempt_id']}/{action}/", {'answers': answers}, format='json')

    def expire(self):
        Attempt.objects.update(deadline=timezone.now() - timedelta(minutes=1))

    def test_start_is_repeatable_and_hides_correct_answers(self):
        first, second = self.start().data, self.start().data
        self.assertEqual(first['attempt_id'], second['attempt_id'])
        self.assertEqual(first['questions'], second['questions'])
        self.assertEqual(len(first['questions']), 2)
        self.assertNotIn('is_correct', str(first))

    def test_cannot_start_outside_window(self):
        self.exam.opens_at = timezone.now() + timedelta(minutes=5)
        self.exam.save()
        self.assertEqual(self.start().status_code, 403)
        self.assertEqual(Attempt.objects.count(), 0)

    def test_deadline_never_passes_window_close(self):
        self.exam.closes_at = timezone.now() + timedelta(minutes=3)
        self.exam.save()
        self.assertLessEqual(self.start().data['remaining_seconds'], 180)

    def test_autosave_then_submit_scores(self):
        paper = self.start().data
        one, two = paper['questions']
        self.assertEqual(self.post(paper, 'answers', {one['id']: self.correct(one)}).status_code, 200)
        result = self.post(paper, 'submit', {two['id']: self.correct(two)}).data
        self.assertEqual((result['status'], result['score']), ('graded', 2))
        self.assertEqual(self.post(paper, 'answers', {one['id']: None}).status_code, 409)
        self.assertEqual(self.post(paper, 'submit', {one['id']: None}).data['score'], 2)

    def test_late_answers_are_ignored(self):
        paper = self.start().data
        one = paper['questions'][0]
        self.expire()
        self.assertEqual(self.post(paper, 'submit', {one['id']: self.correct(one)}).data['score'], 0)

    def test_expired_attempt_is_closed_from_the_dashboard(self):
        self.start()
        self.expire()
        self.assertEqual(self.client.get('/api/exams/').data[0]['score'], 0)

    def test_rejects_foreign_option_and_other_students(self):
        paper = self.start().data
        one, two = paper['questions']
        self.assertEqual(self.post(paper, 'answers', {one['id']: self.correct(two)}).status_code, 400)
        self.client.force_authenticate(Student.objects.create_user('S2', 'pass-for-tests', full_name='Two'))
        self.assertEqual(self.client.get(f"/api/attempts/{paper['attempt_id']}/").status_code, 404)

    def register(self, student_id, password='a-long-password-9'):
        return self.client.post('/api/register/', {
            'full_name': 'New Student', 'student_id': student_id, 'password': password}, format='json')

    def test_sign_up_logs_the_student_in(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.register('NEW-1').status_code, 201)
        self.assertEqual(self.client.get('/api/exams/').status_code, 200)

    def test_sign_up_rejects_taken_ids_and_weak_passwords(self):
        self.assertEqual(self.register('s1').status_code, 400)
        self.assertEqual(self.register('NEW-2', '123').status_code, 400)
        self.assertFalse(Student.objects.filter(student_id='NEW-2').exists())

    def test_repeated_wrong_passwords_are_blocked(self):
        self.client.force_authenticate(None)
        body = {'student_id': 'S1', 'password': 'wrong'}
        codes = [self.client.post('/api/login/', body, format='json').status_code for _ in range(11)]
        self.assertEqual(codes, [400] * 10 + [429])


class PaperExamTests(APITestCase):
    def setUp(self):
        self.student = Student.objects.create_user('S1', 'pass-for-tests', full_name='One')
        self.subject = Subject.objects.create(code='math-1', name='Higher Math 1st Paper')
        self.client.force_authenticate(self.student)

    def make(self, **extra):
        now = timezone.now()
        exam = Exam.objects.create(
            title='Paper', subject=self.subject, opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(hours=1), duration_minutes=30, is_published=True, **extra)
        PaperPage.objects.create(exam=exam, position=1, image=image_to_jpeg(png()))
        return exam

    def start(self, exam):
        return self.client.post(f'/api/exams/{exam.id}/start/').data

    def test_mcq_paper_is_scored_from_the_key(self):
        exam = self.make(paper_type='mcq_paper', answer_key='ABD', question_count=3)
        paper = self.start(exam)
        self.assertEqual(len(paper['questions']), 3)
        self.assertNotIn('ABD', str(paper))
        url = f"/api/attempts/{paper['attempt_id']}/submit/"
        result = self.client.post(url, {'answers': {'1': 0, '2': 1, '3': 0}}, format='json').data
        self.assertEqual((result['score'], result['total_marks']), (2, 3))

    def test_cq_photos_wait_for_marking(self):
        exam = self.make(paper_type='cq_paper', total_marks=50, question_count=5)
        paper = self.start(exam)
        base = f"/api/attempts/{paper['attempt_id']}"
        upload = SimpleUploadedFile('page.png', png(), content_type='image/png')
        sent = self.client.post(f'{base}/photos/', {'photo': upload}, format='multipart')
        self.assertEqual(sent.status_code, 201)
        self.assertEqual(self.client.get(sent.data['url']).status_code, 200)
        result = self.client.post(f'{base}/submit/', {'answers': {}}, format='json').data
        self.assertEqual((result['status'], result['score']), ('submitted', None))
        self.assertEqual(self.client.post(f"{base}/photos/{sent.data['id']}/delete/").status_code, 409)

    def test_paper_is_hidden_before_start_and_photos_are_private(self):
        exam = self.make(paper_type='cq_paper', total_marks=50, question_count=5)
        page = f'/api/pages/{exam.pages.get().id}/'
        self.assertEqual(self.client.get(page).status_code, 404)
        paper = self.start(exam)
        self.assertEqual(self.client.get(page).status_code, 200)
        photo = AnswerPhoto.objects.create(attempt_id=paper['attempt_id'], image=image_to_jpeg(png()))
        self.client.force_authenticate(Student.objects.create_user('S2', 'pass-for-tests', full_name='Two'))
        self.assertEqual(self.client.get(f'/api/photos/{photo.id}/').status_code, 404)

    def test_teacher_can_upload_a_paper_in_admin(self):
        self.client.force_authenticate(None)
        self.client.force_login(Student.objects.create_superuser('T1', 'pass-for-tests', full_name='Teacher'))
        response = self.client.post('/admin/core/exam/add/', {
            'title': 'Uploaded', 'subject': self.subject.id, 'paper_type': 'mcq_paper',
            'paper_upload': [SimpleUploadedFile('1.png', png()), SimpleUploadedFile('2.png', png())],
            'answer_key': 'কখ CD', 'total_marks': '', 'question_count': '',
            'opens_at_0': '2030-01-01', 'opens_at_1': '10:00', 'closes_at_0': '2030-01-02', 'closes_at_1': '10:00',
            'duration_minutes': 20}, format='multipart')
        self.assertEqual(response.status_code, 302)
        exam = Exam.objects.get(title='Uploaded')
        self.assertEqual((exam.answer_key, exam.question_count, exam.pages.count()), ('ABCD', 4, 2))

    def test_answer_sheet_waits_for_the_exam_to_close(self):
        exam = self.make(paper_type='cq_paper', total_marks=50, question_count=5)
        answer = PaperPage.objects.create(exam=exam, position=1, image=image_to_jpeg(png()), is_answer=True)
        url = f'/api/pages/{answer.id}/'
        paper = self.start(exam)
        self.assertEqual(len(paper['pages']), 1)  # the answer sheet is not part of the question paper
        self.assertEqual(self.client.get(url).status_code, 404)
        AnswerPhoto.objects.create(attempt_id=paper['attempt_id'], image=image_to_jpeg(png()))
        base = f"/api/attempts/{paper['attempt_id']}"
        result = self.client.post(f'{base}/submit/', {'answers': {}}, format='json').data
        self.assertEqual(result['solution']['pages'], [])
        self.assertEqual(self.client.get(url).status_code, 404)
        Exam.objects.filter(pk=exam.pk).update(closes_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get(f'{base}/').data['solution']['pages'], [url])
        self.assertEqual(self.client.get(url).status_code, 200)
        AnswerPhoto.objects.all().delete()  # nothing handed in, no answer sheet
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_pdf_becomes_pages(self):
        out = io.BytesIO()
        Image.new('RGB', (200, 300), 'white').save(out, 'PDF')
        self.assertEqual(len(paper_pages([SimpleUploadedFile('p.pdf', out.getvalue())])), 1)


def png():
    out = io.BytesIO()
    Image.new('RGB', (40, 60), 'white').save(out, 'PNG')
    return out.getvalue()


class ProfileTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.student = Student.objects.create_user('P1', 'old-password-123', full_name='Old Name')
        self.client.force_login(self.student)

    def test_name_changes_but_student_id_does_not(self):
        data = self.client.post('/api/profile/', {'full_name': '  New   Name ', 'student_id': 'X'}, format='json').data
        self.assertEqual((data['full_name'], data['student_id']), ('New Name', 'P1'))

    def test_password_change_needs_the_current_one(self):
        def change(current):
            return self.client.post('/api/password/', {'current': current, 'new': 'fresh-password-456'}, format='json')
        self.assertEqual(change('wrong').status_code, 400)
        self.assertEqual(change('old-password-123').status_code, 200)
        self.assertEqual(self.client.get('/api/profile/').status_code, 200)  # still logged in
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password('fresh-password-456'))

    def test_log_out(self):
        self.assertEqual(self.client.post('/api/logout/').status_code, 200)
        self.assertEqual(self.client.get('/api/profile/').status_code, 403)
