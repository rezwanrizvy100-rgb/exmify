from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from core.models import Student

from . import ai, pictures
from .models import Comment, Post


@patch.dict('os.environ', {'GEMINI_API_KEY': 'test'})
@patch.object(ai, 'SYNC', True)
@patch.object(ai, 'generate', return_value='Hello!')
class BuddyTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.student = Student.objects.create_user('S1', 'pass-for-tests', full_name='One')
        self.client.force_authenticate(self.student)

    def test_buddy_joins_a_post_and_answers_back(self, generate):
        self.client.post('/api/posts/', {'text': 'Studying physics tonight'}, format='multipart')
        post = Post.objects.get(author=self.student)
        self.assertEqual(Comment.objects.filter(post=post).count(), 1)
        self.assertEqual(post.likes.count(), 1)
        self.client.post(f'/api/posts/{post.id}/comment/', {'text': 'thanks'}, format='json')
        self.assertEqual(Comment.objects.filter(post=post).count(), 3)

    def test_buddies_talk_among_themselves(self, generate):
        self.client.get('/api/posts/')
        post = Post.objects.get(author__student_id__in=ai.BOTS)
        self.assertEqual(post.comments.count(), 2)
        self.assertEqual(post.likes.count(), 2)
        self.client.get('/api/posts/')
        self.assertEqual(Post.objects.filter(author__student_id__in=ai.BOTS).count(), 1)
        profile = self.client.get(f'/api/ai-buddies/{post.author.student_id}/').data
        self.assertEqual(profile['posts'], 1)

    def test_story_is_separate_and_expires(self, generate):
        self.client.post('/api/stories/', {'text': 'Revision night'}, format='multipart')
        self.assertEqual(self.client.get('/api/stories/').data[0]['items'][0]['text'], 'Revision night')
        self.assertNotIn('Revision night', [p['text'] for p in self.client.get('/api/posts/').data])
        Post.objects.filter(story=True).update(created=timezone.now() - timedelta(hours=25))
        self.assertEqual(self.client.get('/api/stories/').data, [])

    def test_live_session_sends_a_real_picture(self, generate):
        generate.return_value = 'Here it is.\n---\nplant cell'
        found = {'url': 'https://upload.wikimedia.org/a.png', 'page': 'p', 'credit': 'c'}
        body = {'bot': 'ai.nova', 'live': True, 'messages': [{'role': 'me', 'text': 'explain cells'}]}
        with patch.object(pictures, 'find', return_value=found) as find:
            job = self.client.post('/api/ai-chat/', body, format='json').data['job']
        find.assert_called_once_with('plant cell')
        reply = self.client.get(f'/api/ai-chat/?job={job}').data
        self.assertEqual(reply, {'state': 'done', 'text': 'Here it is.', 'picture': found})

    def test_buddy_remembers_the_picture_it_sent(self, generate):
        picture = {'url': 'u', 'page': 'p', 'credit': 'Ann'}
        body = {'bot': 'ai.nova', 'messages': [
            {'role': 'me', 'text': 'a cell'}, {'role': 'ai', 'text': 'Here.', 'picture': picture},
            {'role': 'me', 'text': 'who made it'}]}
        self.client.post('/api/ai-chat/', body, format='json')
        history = generate.call_args.args[2]
        self.assertIn('attached a picture', history[-1]['parts'][0]['text'])

    def test_private_chat(self, generate):
        body = {'bot': 'ai.nova', 'messages': [{'role': 'me', 'text': 'hi'}]}
        job = self.client.post('/api/ai-chat/', body, format='json').data['job']
        reply = self.client.get(f'/api/ai-chat/?job={job}').data
        self.assertEqual(reply, {'state': 'done', 'text': 'Hello!'})

    def test_bad_messages_are_refused(self, generate):
        for body in ({'bot': 'x', 'messages': []}, {'bot': 'ai.nova', 'messages': [{'text': 'a' * 501}]}):
            self.assertEqual(self.client.post('/api/ai-chat/', body, format='json').status_code, 400)
