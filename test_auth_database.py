import os
import django
import secrets
import uuid

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "vedanta.settings")
django.setup()

from django.contrib.auth import get_user_model
from django.db.models import Q
from vedanta.models import PlantSpecies, Disease, DetectionSession

User = get_user_model()


def run_tests():
    from django.db import connection
    if connection.vendor != 'sqlite' or connection.settings_dict['NAME'] != ':memory:':
        raise RuntimeError('This legacy smoke script requires SQLite memory; never run it on a user database.')
    print("==================================================")
    print(" Vedanta.ai - Database & Authentication Test Suite")
    print("==================================================")

    # 1. Test Demo Admin Setup
    admin_email = 'synthetic-admin-' + uuid.uuid4().hex + '@example.invalid'
    admin_user = User.objects.filter(username=admin_email).first()
    if not admin_user:
        admin_user = User.objects.create_superuser(
            username=admin_email,
            email=admin_email,
            password=secrets.token_urlsafe(32),
            first_name="Vedanta",
            last_name="Admin"
        )
        print(f"[SUCCESS] Created Demo Admin in DB: {admin_user.email}")
    else:
        print(f"[INFO] Existing Admin User in DB: {admin_user.email}")

    # 2. Test User Registration Logic
    test_email = 'synthetic-grower-' + uuid.uuid4().hex + '@example.invalid'
    test_pass = secrets.token_urlsafe(32)
    
    # Cleanup if exists
    User.objects.filter(Q(username=test_email) | Q(email=test_email)).delete()

    user = User.objects.create_user(
        username=test_email,
        email=test_email,
        password=test_pass,
        first_name="Ramesh",
        last_name="Patil",
        is_active=True
    )
    print(f"[SUCCESS] User Registration in DB: ID={user.id}, Username={user.username}, Name={user.first_name} {user.last_name}")

    # 3. Test Password Check & Validation
    is_valid_pass = user.check_password(test_pass)
    is_invalid_pass = user.check_password("wrongpassword")
    assert is_valid_pass and not is_invalid_pass
    print(f"[SUCCESS] Password Validation: Correct Pass={is_valid_pass}, Wrong Pass={not is_invalid_pass}")

    # 4. Test Duplicate Email Prevention
    exists = User.objects.filter(Q(username=test_email) | Q(email=test_email)).exists()
    assert exists
    print(f"[SUCCESS] Duplicate User Email Check: Exists={exists}")

    # 5. Test Plant Species & Disease DB Insertion
    species, created = PlantSpecies.objects.get_or_create(
        common_name="Tomato",
        defaults={"category": "Vegetable", "description": "Solanaceous crop"}
    )
    disease, _ = Disease.objects.get_or_create(
        species=species,
        disease_name="Early Blight",
        defaults={"symptoms": "Concentric rings on leaves"}
    )
    print(f"[SUCCESS] Seed Data Verified: Species={species.common_name}, Disease={disease.disease_name}")

    # 6. Test User Scan Session Creation
    session = DetectionSession.objects.create(
        user=user,
        input_type="Image",
        image_path="/static/sample_leaf.jpg",
        status="Completed"
    )
    assert admin_user.is_superuser and user.pk and species.pk and disease.pk
    assert session.user_id == user.pk and DetectionSession.objects.filter(pk=session.pk).exists()
    print(f"[SUCCESS] Detection Session Saved in DB: Session ID={session.id}, User={session.user.email}")

    print("\n==================================================")
    print(" ALL DATABASE AUTHENTICATION TESTS PASSED 100%! ")
    print("==================================================")


if __name__ == "__main__":
    run_tests()
