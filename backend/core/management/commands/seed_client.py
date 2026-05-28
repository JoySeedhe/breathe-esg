from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from core.models import Client, UserProfile

User = get_user_model()

DEMO_USERNAME = "monika"
DEMO_PASSWORD = "esgMonika@"
DEMO_EMAIL = "monika@demo.com"


class Command(BaseCommand):
    help = 'Create the "demo" client, demo analyst user, and UserProfile if they do not exist.'

    def handle(self, *args, **options):
        client, created = Client.objects.get_or_create(
            slug="demo",
            defaults={"name": "Demo Corp"},
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f"Created client: {client.name}"))
        else:
            self.stdout.write(f"Client exists: {client.name}")

        user, u_created = User.objects.get_or_create(
            username=DEMO_USERNAME,
            defaults={"email": DEMO_EMAIL, "is_staff": False},
        )
        if u_created:
            user.set_password(DEMO_PASSWORD)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Created user: {DEMO_USERNAME} / {DEMO_PASSWORD}"))
        else:
            # Ensure password is set correctly on existing user
            user.set_password(DEMO_PASSWORD)
            user.save()
            self.stdout.write(f"User exists: {DEMO_USERNAME} (password reset to {DEMO_PASSWORD})")

        profile, p_created = UserProfile.objects.get_or_create(
            user=user,
            defaults={"client": client, "role": "analyst"},
        )
        if not p_created and profile.client != client:
            profile.client = client
            profile.save()

        if p_created:
            self.stdout.write(self.style.SUCCESS(f"Created UserProfile: {DEMO_USERNAME} → {client.slug}"))
        else:
            self.stdout.write(f"UserProfile exists: {DEMO_USERNAME} → {profile.client.slug}")

        self.stdout.write(self.style.SUCCESS(
            f"\nDemo credentials: username={DEMO_USERNAME}  password={DEMO_PASSWORD}"
        ))
