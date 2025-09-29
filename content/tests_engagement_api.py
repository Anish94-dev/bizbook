from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse

from content.models import Post
from interactions.models import Like, Reaction


User = get_user_model()


class EngagementAPITests(TestCase):
    def setUp(self):
        self.client = Client()
        self.author = User.objects.create_user(username='author', email='a@example.com', password='pass')
        self.viewer = User.objects.create_user(username='viewer', email='v@example.com', password='pass')
        self.client.force_login(self.viewer)
        self.post = Post.objects.create(author=self.author, content='Hello world!')

    def _post_json(self, url_name, payload_dict):
        """Helper to POST JSON payloads to named URLs under the content app."""
        return self.client.post(
            reverse(f'content:{url_name}'),
            data=payload_dict,
            content_type='application/json',
        )

    def _payload(self, **overrides):
        base = {
            'content_type': 'post',
            'content_id': str(self.post.id),
        }
        base.update(overrides)
        return base

    def test_set_reaction_creates_like_and_increments_count(self):
        # Initially no likes or reactions
        self.assertEqual(Like.objects.count(), 0)
        self.assertEqual(Reaction.objects.count(), 0)
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 0)

        # Set a non-like reaction (e.g., love) should also create a Like and increment likes_count
        resp = self._post_json('set_reaction', self._payload(reaction_type='love'))
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['user_reaction'], 'love')

        # DB assertions
        self.assertTrue(Like.objects.filter(user=self.viewer, post=self.post).exists())
        self.assertTrue(Reaction.objects.filter(user=self.viewer, post=self.post, reaction_type='love').exists())

        # likes_count should be 1
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 1)
        self.assertEqual(data['likes_count'], 1)

        # reactions summary must include total 1 and love:1
        self.assertIn('reactions', data)
        self.assertEqual(data['reactions'].get('total'), 1)
        self.assertEqual(data['reactions'].get('love'), 1)

    def test_update_reaction_type_keeps_like_count_constant(self):
        # Create initial reaction
        self._post_json('set_reaction', self._payload(reaction_type='wow'))
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 1)

        # Update to a different reaction type
        resp = self._post_json('set_reaction', self._payload(reaction_type='haha'))
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data['user_reaction'], 'haha')

        # Ensure single Reaction updated and likes_count unchanged
        self.assertEqual(Reaction.objects.filter(user=self.viewer, post=self.post).count(), 1)
        self.assertTrue(Reaction.objects.filter(user=self.viewer, post=self.post, reaction_type='haha').exists())
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 1)
        self.assertEqual(data['likes_count'], 1)

    def test_remove_reaction_does_not_unlike(self):
        # Set reaction first
        self._post_json('set_reaction', self._payload(reaction_type='care'))
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 1)
        self.assertTrue(Like.objects.filter(user=self.viewer, post=self.post).exists())
        self.assertTrue(Reaction.objects.filter(user=self.viewer, post=self.post).exists())

        # Remove reaction
        resp = self._post_json('remove_reaction', self._payload())
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data['success'])
        self.assertIsNone(data.get('user_reaction'))

        # Reaction gone, Like remains and likes_count unchanged
        self.assertFalse(Reaction.objects.filter(user=self.viewer, post=self.post).exists())
        self.assertTrue(Like.objects.filter(user=self.viewer, post=self.post).exists())
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 1)

    def test_toggle_like_unlike_removes_reaction_and_decrements(self):
        # Like via reaction first
        self._post_json('set_reaction', self._payload(reaction_type='angry'))
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 1)
        self.assertTrue(Reaction.objects.filter(user=self.viewer, post=self.post).exists())

        # Toggle like -> unlike, should remove Reaction and decrement likes_count
        resp = self._post_json('toggle_like', self._payload())
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data['success'])
        self.assertFalse(data['is_liked'])

        # DB assertions
        self.assertFalse(Like.objects.filter(user=self.viewer, post=self.post).exists())
        self.assertFalse(Reaction.objects.filter(user=self.viewer, post=self.post).exists())
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 0)

    def test_set_reaction_twice_is_idempotent_for_likes_count(self):
        # First reaction creates like and increments
        self._post_json('set_reaction', self._payload(reaction_type='sad'))
        # Second reaction (update) should not change likes_count
        self._post_json('set_reaction', self._payload(reaction_type='wow'))

        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 1)
        self.assertTrue(Like.objects.filter(user=self.viewer, post=self.post).exists())
        self.assertTrue(Reaction.objects.filter(user=self.viewer, post=self.post, reaction_type='wow').exists())

    def test_get_content_engagement_reflects_user_reaction_and_counts(self):
        # Create two different users' reactions to verify counts
        self._post_json('set_reaction', self._payload(reaction_type='like'))

        # Another user reacts 'love'
        other = User.objects.create_user(username='other', email='o@example.com', password='pass')
        other_client = Client()
        other_client.force_login(other)
        other_client.post(
            reverse('content:set_reaction'),
            data={
                'content_type': 'post',
                'content_id': str(self.post.id),
                'reaction_type': 'love',
            },
            content_type='application/json',
        )

        # Fetch engagement as the original viewer
        engagement_url = reverse('content:get_content_engagement', args=['post', str(self.post.id)])
        resp = self.client.get(engagement_url)
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data['success'])
        payload = data['engagement']

        # likes_count should be 2 (two users reacted, with likes auto-created)
        self.assertEqual(payload['likes_count'], 2)
        # user_reaction should be 'like' for current viewer
        self.assertEqual(payload['user_reaction'], 'like')
        # reactions breakdown should reflect one like and one love, total 2
        self.assertEqual(payload['reactions'].get('like'), 1)
        self.assertEqual(payload['reactions'].get('love'), 1)
        self.assertEqual(payload['reactions'].get('total'), 2)
