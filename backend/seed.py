import sys
import os

# Add backend directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import engine, SessionLocal, Base
import models
from auth import get_password_hash


def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    demo_users = [
        {
            "id": "usr_admin_1",
            "email": "admin@exam.edu",
            "full_name": "System Administrator",
            "password": "Admin123!",
            "role": "admin",
            "is_active": True,
        },
        {
            "id": "usr_examiner_1",
            "email": "examiner@exam.edu",
            "full_name": "Dr. Sarah Connor",
            "password": "Examiner123!",
            "role": "examiner",
            "is_active": True,
        },
        {
            "id": "usr_examiner_2",
            "email": "examiner2@exam.edu",
            "full_name": "Prof. Alan Turing",
            "password": "Examiner123!",
            "role": "examiner",
            "is_active": True,
        },
        {
            "id": "usr_cand_1",
            "email": "candidate@exam.edu",
            "full_name": "Alice Smith",
            "password": "Candidate123!",
            "role": "candidate",
            "is_active": True,
        },
    ]

    # Candidate 2..15
    for i in range(2, 16):
        demo_users.append({
            "id": f"usr_cand_{i}",
            "email": f"candidate{i}@exam.edu",
            "full_name": f"Candidate {i}",
            "password": "Candidate123!",
            "role": "candidate",
            "is_active": True,
        })

    for user_data in demo_users:
        existing = db.query(models.User).filter(models.User.email == user_data["email"]).first()
        if not existing:
            user = models.User(
                id=user_data["id"],
                email=user_data["email"],
                full_name=user_data["full_name"],
                hashed_password=get_password_hash(user_data["password"]),
                role=user_data["role"],
                is_active=user_data["is_active"],
            )
            db.add(user)

    db.commit()
    print("Database successfully seeded with demo credentials.")
    db.close()


if __name__ == "__main__":
    seed_database()
