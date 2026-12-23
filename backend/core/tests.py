from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Attempt, Exam, Option, Question, Student, Subject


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
