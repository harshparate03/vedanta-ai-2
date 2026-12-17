import os
import django
import tempfile
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "vedanta.settings")
django.setup()

from django.contrib.auth import get_user_model
from vedanta.ai_engine import analyze_plant_leaf_image
from vedanta.models import DetectionSession, DetectionResult, Disease, PlantSpecies

User = get_user_model()


def test_ai_pipeline():
    from django.db import connection
    if connection.vendor != 'sqlite' or connection.settings_dict['NAME'] != ':memory:':
        raise RuntimeError('This legacy smoke script requires SQLite memory; never run it on a user database.')
    print("==================================================")
    print(" Vedanta.ai - AI & Bounding Box Smoke Test")
    print("==================================================")

    # 1. Test image path
    sample_image = os.path.join(os.path.dirname(__file__), "static", "images", "bacterial_leaf_spot_demo.jpg")
    print(f"Sample Leaf Image: {sample_image}")

    # 2. Run PyTorch YOLO Inference & Image Annotation
    print("\nExecuting configured YOLO backend inference...")
    with tempfile.TemporaryDirectory() as artifacts:
        res = analyze_plant_leaf_image(sample_image, include_guidance=False, artifact_dir=artifacts)
        assert isinstance(res['bounding_boxes'], list)
        assert 0 <= res['confidence_score'] <= 100
        assert (Path(artifacts) / 'annotated' / Path(res['annotated_image_path']).name).is_file()

    print("\n[SUCCESS] AI Inference Pipeline Completed!")
    print(f"  Diagnosed Condition : {res['disease_name']} ({res['scientific_name']})")
    print(f"  Confidence Score    : {res['confidence_score']}%")
    print(f"  Severity Rating     : {res['severity']}")
    print(f"  Detecting Model     : {res.get('detecting_model', 'N/A')}")
    print(f"  Affected Area       : {res['affected_percentage']}%")
    print(f"  Annotated Image URL : {res['annotated_image_path']}")
    print(f"  Bounding Boxes Count: {len(res['bounding_boxes'])}")

    # 3. Verify PostgreSQL DB Records Creation
    from vedanta.models import AIModel
    import uuid
    user_obj = User.objects.create_user('synthetic-inference-' + uuid.uuid4().hex)
    session = DetectionSession.objects.create(
        user=user_obj,
        input_type="Image",
        image_path=res["annotated_image_path"],
        status="Completed"
    )

    species, _ = PlantSpecies.objects.get_or_create(common_name=res.get("species", "Crop"))
    disease, _ = Disease.objects.get_or_create(
        species=species,
        disease_name=res["disease_name"],
        defaults={"scientific_name": res["scientific_name"]}
    )

    detecting_model_name = res.get("detecting_model")
    ai_model_obj = AIModel.objects.filter(model_name__icontains=detecting_model_name).first() if detecting_model_name else None

    result = DetectionResult.objects.create(
        session=session,
        disease=disease,
        model=ai_model_obj,
        confidence_score=res["confidence_score"],
        affected_percentage=res["affected_percentage"]
    )
    assert result.session.user_id == user_obj.pk and result.disease_id == disease.pk

    print("\n[SUCCESS] Isolated SQLite Database Records Saved!")
    print(f"  Session ID in DB : #{session.id}")
    print(f"  Result ID in DB  : #{result.id}")
    print(f"  Model in DB      : {result.model.model_name if result.model else 'None'}")
    print(f"  Disease ID in DB : #{disease.id}")

    print("\n==================================================")
    print(" YOLO inference, annotation and persistence assertions passed. ")
    print("==================================================")


if __name__ == "__main__":
    test_ai_pipeline()
