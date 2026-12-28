import datetime

from django.db.models import Count
from django.test import override_settings
from django.urls import reverse

from juntagrico.entity.subs import SubscriptionPart

from test import JuntagricoCustomSubTestCase


class CustomSubTests(JuntagricoCustomSubTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.create_subscription_content(cls.subscription1)
        cls.create_product()
        cls.create_product(
            "2",
            name="Wochenkäse klein",
            units=2,
            unit_multiplier=100,
            unit_name="Gramm",
            user_editable=False
        )

    @override_settings(ROOT_URLCONF='testurls_downgraded')
    def testOldSub(self):
        self.assertGet(reverse('subscription-landing'))
        self.assertGet(reverse('subscription-single', args=[self.subscription1.pk]))

    def testSub(self):
        self.assertGet(reverse('subscription-landing'), code=302)
        self.assertGet(reverse('subscription-single', args=[self.subscription1.pk]))

    def testContentChange(self):
        self.assertGet(reverse('content_edit', args=[self.subscription1.pk]))
        self.assertPost(reverse('content_edit', args=[self.subscription1.pk]), {
            'saveContent': True, 'amount1': '0', 'amount2': '0', 'amount3': '1', 'amount4': '1'
        }, code=302)
        self.subscription1.refresh_from_db()
        self.assertEqual(self.subscription1.custom.future_products.aggregate(Count('amount'))['amount__count'], 1)

    def addPart(self, subscription_type=None):
        return SubscriptionPart.objects.create(
            subscription=self.subscription1,
            type=subscription_type or self.sub_type,
            activation_date=datetime.date.today()
        )

    def assertFutureSize(self, size):
        response = self.assertGet(reverse('content_edit', args=[self.subscription1.pk]))
        self.assertEqual(response.context['future_subscription_size'], size)

    def testCancelPart(self):
        part = self.addPart()
        self.assertFutureSize(2)
        response = self.assertGet(reverse('part-cancel', args=[part.pk]), code=302)
        self.assertRedirects(response, reverse('content_edit', args=[self.subscription1.pk]))
        part.refresh_from_db()
        self.assertIsNotNone(part.cancellation_date)
        # the canceled part must not be filled with content anymore
        self.assertFutureSize(1)

    def testCancelPartOfOtherMember(self):
        part = self.addPart()
        self.assertGet(reverse('part-cancel', args=[part.pk]), code=302, member=self.admin)
        part.refresh_from_db()
        self.assertIsNone(part.cancellation_date)

    def testCancelLastPart(self):
        response = self.assertGet(reverse('part-cancel', args=[self.subscription1.parts.get().pk]), code=302)
        self.assertNotEqual(response.url, reverse('content_edit', args=[self.subscription1.pk]))
        self.subscription1.refresh_from_db()
        self.assertTrue(self.subscription1.canceled)
        # content can still be edited until the subscription ends
        self.assertFutureSize(1)

    def testChangePart(self):
        new_type = self.create_sub_type(self.sub_type.bundle, shares=0)
        part = self.subscription1.parts.get()
        response = self.assertPost(reverse('part-change', args=[part.pk]), {'part_type': new_type.pk}, code=302)
        self.assertRedirects(response, reverse('content_edit', args=[self.subscription1.pk]))
        # only the new part counts
        self.assertFutureSize(1)

    def testChangeList(self):
        self.assertGet(reverse('content_change_list'), code=302)
        self.assertGet(reverse('content_change_list'), member=self.admin)
