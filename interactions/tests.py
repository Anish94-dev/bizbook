from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from content.models import Post
from interactions.models import Notification

User = get_user_model()


class InteractionAPITests(TestCase):
	def setUp(self):
		self.user1 = User.objects.create_user(username='u1', email='u1@example.com', password='pass')
		self.user2 = User.objects.create_user(username='u2', email='u2@example.com', password='pass')
		self.client = Client()
		# Force login bypassing authentication backend username/email differences
		self.client.force_login(self.user1)
		self.client.cookies['csrftoken'] = 'testtoken'
		self.post = Post.objects.create(author=self.user2, content='Hello world')

	def _post_json(self, url_name, payload):
		return self.client.post(
			reverse(url_name),
			data=payload,
			content_type='application/json',
			HTTP_X_CSRFTOKEN='testtoken'
		)

	def test_follow_user_creates_notification(self):
		resp = self._post_json('accounts:api_follow_user', f'{{"user_id":"{self.user2.id}"}}')
		self.assertEqual(resp.status_code, 200)
		self.assertTrue(Notification.objects.filter(recipient=self.user2, notification_type='follow').exists())

	def test_like_post_creates_notification(self):
		resp = self._post_json('accounts:api_like_content', f'{{"content_type":"post","content_id":"{self.post.id}"}}')
		self.assertEqual(resp.status_code, 200)
		self.assertTrue(Notification.objects.filter(recipient=self.user2, notification_type='like').exists())

	def test_unread_notifications_endpoint(self):
		Notification.objects.create(recipient=self.user1, notification_type='system', title='Test', message='Msg')
		resp = self.client.get(reverse('accounts:api_unread_notifications'))
		self.assertEqual(resp.status_code, 200)
		data = resp.json()
		self.assertGreaterEqual(data['count'], 1)

	def test_mark_notifications_read(self):
		n = Notification.objects.create(recipient=self.user1, notification_type='system', title='Test', message='Msg')
		resp = self._post_json('accounts:api_mark_notifications_read', f'{{"ids":["{n.id}"]}}')
		self.assertEqual(resp.status_code, 200)
		n.refresh_from_db()
		self.assertTrue(n.is_read)
