import torch
import torch.nn.functional as F
from torchvision import transforms, models
from PIL import Image
import json
import os
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "models")

MODEL_PATH = os.path.join(MODELS_DIR, "plant_disease_model.pth")
CLASS_INDEX_PATH = os.path.join(MODELS_DIR, "class_index.json")

model = None
idx_to_label = None
clip_model = None
clip_processor = None
resnet_feature_extractor = None


SUPPORTED_CROPS = [
    "cassava", "yam", "rice", "maize", "sorghum", "cowpea",
    "tomato", "pepper", "okra", "melon", "spinach", "potato",
    "apple", "cherry", "grape", "orange", "peach", "blueberry",
    "raspberry", "strawberry", "soybean", "squash",
    "groundnut", "millet", "plantain", "banana", "cocoyam",
    "onion", "garden_egg", "ginger", "cocoa", "sweet_potato",
    "watermelon", "cabbage", "carrot", "mango", "cucumber",
    "pineapple", "cashew", "coconut", "oil_palm", "sesame",
    "fluted_pumpkin", "jute_leaf", "bitter_leaf", "amaranthus",
    "sugarcane", "garlic", "green_bean", "citrus"
]

ALL_CROP_DISEASES = {
    "cassava": {
        "healthy": "Healthy",
        "mosaic": "Cassava Mosaic Disease",
        "bacterial_blight": "Bacterial Blight",
        "anthracnose": "Anthracnose",
        "root_rot": "Root Rot",
        "green_mite": "Green Mite Infestation",
        "mealybug": "Cassava Mealybug",
    },
    "yam": {
        "healthy": "Healthy",
        "mosaic": "Yam Mosaic Virus",
        "leaf_spot": "Leaf Spot",
        "tuber_rot": "Tuber Rot",
        "anthracnose": "Anthracnose",
        "yam_beetle": "Yam Beetle Damage",
        "nematode": "Yam Nematode Damage",
    },
    "rice": {
        "healthy": "Healthy",
        "blast": "Rice Blast",
        "brown_spot": "Brown Spot",
        "leaf_blight": "Bacterial Leaf Blight",
        "rice_stemborer": "Stem Borer Infestation",
        "mildew": "Downy Mildew",
        "rice_yellow_mottle": "Rice Yellow Mottle Virus",
    },
    "maize": {
        "healthy": "Healthy",
        "common_rust": "Common Rust",
        "northern_leaf_blight": "Northern Leaf Blight",
        "gray_leaf_spot": "Gray Leaf Spot",
        "streak": "Maize Streak Virus",
        "fall_armyworm": "Fall Armyworm",
        "stem_borer": "Maize Stem Borer",
    },
    "sorghum": {
        "healthy": "Healthy",
        "mildew": "Downy Mildew",
        "grain_mold": "Grain Mold",
        "stem_borer": "Stem Borer",
        "striga": "Striga Weed Damage",
        "anthracnose": "Anthracnose",
    },
    "cowpea": {
        "healthy": "Healthy",
        "mosaic": "Cowpea Mosaic Virus",
        "bacterial_blight": "Bacterial Blight",
        "anthracnose": "Anthracnose",
        "aphids": "Aphid Infestation",
        "pod_borer": "Pod Borer",
        "thrips": "Thrips Infestation",
    },
    "tomato": {
        "healthy": "Healthy",
        "early_blight": "Early Blight",
        "late_blight": "Late Blight",
        "leaf_mold": "Leaf Mold",
        "bacterial_spot": "Bacterial Spot",
        "tuta_absoluta": "Tuta Absoluta (Tomato Leaf Miner)",
        "whitefly": "Whitefly Infestation",
        "spider_mite": "Spider Mites",
        "septoria_leaf_spot": "Septoria Leaf Spot",
        "yellow_leaf_curl": "Tomato Yellow Leaf Curl Virus",
    },
    "pepper": {
        "healthy": "Healthy",
        "bacterial_wilt": "Bacterial Wilt",
        "anthracnose": "Anthracnose",
        "powdery_mildew": "Powdery Mildew",
        "pepper_moth": "Pepper Gypsy Moth",
        "thrips": "Thrips Infestation",
        "leaf_spot": "Cercospora Leaf Spot",
    },
    "okra": {
        "healthy": "Healthy",
        "powdery_mildew": "Powdery Mildew",
        "fusarium_wilt": "Fusarium Wilt",
        "leaf_curl": "Leaf Curl Virus",
        "fruit_borer": "Fruit Borer",
        "jassid": "Jassid Infestation",
        "yellow_vein_mosaic": "Okra Yellow Vein Mosaic Virus",
    },
    "melon": {
        "healthy": "Healthy",
        "powdery_mildew": "Powdery Mildew",
        "downy_mildew": "Downy Mildew",
        "fusarium_wilt": "Fusarium Wilt",
        "cucumber_mosaic": "Cucumber Mosaic Virus",
        "aphids": "Aphid Infestation",
        "anthracnose": "Anthracnose",
    },
    "spinach": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "downy_mildew": "Downy Mildew",
        "aphids": "Aphid Infestation",
        "caterpillars": "Caterpillar Damage",
    },
    "apple": {
        "healthy": "Healthy",
        "apple_scab": "Apple Scab",
        "black_rot": "Black Rot",
        "cedar_apple_rust": "Cedar Apple Rust",
    },
    "cherry": {
        "healthy": "Healthy",
        "powdery_mildew": "Powdery Mildew",
    },
    "grape": {
        "healthy": "Healthy",
        "black_rot": "Black Rot",
        "esca": "Esca (Black Measles)",
        "leaf_blight": "Leaf Blight",
        "downy_mildew": "Downy Mildew",
    },
    "potato": {
        "healthy": "Healthy",
        "early_blight": "Early Blight",
        "late_blight": "Late Blight",
        "black_scurf": "Black Scurf",
    },
    "strawberry": {
        "healthy": "Healthy",
        "leaf_scorch": "Leaf Scorch",
    },
    "blueberry": {"healthy": "Healthy"},
    "raspberry": {"healthy": "Healthy"},
    "soybean": {"healthy": "Healthy", "rust": "Soybean Rust", "bacterial_blight": "Bacterial Blight"},
    "squash": {"healthy": "Healthy", "powdery_mildew": "Powdery Mildew"},
    "orange": {"healthy": "Healthy", "citrus_greening": "Citrus Greening (Haunglongbing)", "canker": "Citrus Canker", "scab": "Citrus Scab"},
    "peach": {"healthy": "Healthy", "bacterial_spot": "Bacterial Spot"},
    "pepper_bell": {"healthy": "Healthy", "bacterial_spot": "Bacterial Spot"},
    "groundnut": {
        "healthy": "Healthy",
        "leaf_spot": "Early Leaf Spot",
        "rust": "Groundnut Rust",
        "rosette": "Groundnut Rosette Virus",
        "aflatoxin": "Aflatoxin Contamination",
        "stem_rot": "Stem Rot",
    },
    "millet": {
        "healthy": "Healthy",
        "mildew": "Downy Mildew",
        "blast": "Millet Blast",
        "smut": "Millet Smut",
        "ergot": "Ergot",
        "stem_borer": "Stem Borer",
    },
    "plantain": {
        "healthy": "Healthy",
        "black_sigatoka": "Black Sigatoka",
        "fusarium_wilt": "Fusarium Wilt (Panama Disease)",
        "bunchy_top": "Bunchy Top Virus",
        "banana_weevil": "Banana Weevil",
    },
    "banana": {
        "healthy": "Healthy",
        "black_sigatoka": "Black Sigatoka",
        "fusarium_wilt": "Fusarium Wilt (Panama Disease)",
        "bunchy_top": "Bunchy Top Virus",
        "banana_weevil": "Banana Weevil",
    },
    "cocoyam": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "corm_rot": "Corm Rot",
        "mosaic": "Cocoyam Mosaic Virus",
        "root_knot_nematode": "Root Knot Nematode",
    },
    "onion": {
        "healthy": "Healthy",
        "purple_blotch": "Purple Blotch",
        "mildew": "Downy Mildew",
        "thrips": "Thrips Infestation",
        "neck_rot": "Neck Rot",
        "smut": "Onion Smut",
    },
    "garden_egg": {
        "healthy": "Healthy",
        "bacterial_wilt": "Bacterial Wilt",
        "fruit_borer": "Fruit Borer",
        "powdery_mildew": "Powdery Mildew",
        "leaf_spot": "Leaf Spot",
        "aphids": "Aphid Infestation",
    },
    "ginger": {
        "healthy": "Healthy",
        "soft_rot": "Soft Rot",
        "leaf_spot": "Leaf Spot",
        "rhizome_rot": "Rhizome Rot",
        "bacterial_wilt": "Bacterial Wilt",
        "nematode": "Root Knot Nematode",
    },
    "cocoa": {
        "healthy": "Healthy",
        "black_pod": "Black Pod Disease",
        "witches_broom": "Witches Broom",
        "cocoa_swollen_shoot": "Cocoa Swollen Shoot Virus",
        "mirid_bug": "Mirid Bug Infestation",
        "anthracnose": "Anthracnose",
    },
    "sweet_potato": {
        "healthy": "Healthy",
        "weevil": "Sweet Potato Weevil",
        "leaf_spot": "Leaf Spot",
        "virus": "Sweet Potato Virus",
        "scurf": "Scurf",
        "root_rot": "Root Rot",
    },
    "watermelon": {
        "healthy": "Healthy",
        "anthracnose": "Anthracnose",
        "powdery_mildew": "Powdery Mildew",
        "mildew": "Downy Mildew",
        "fusarium_wilt": "Fusarium Wilt",
        "bacterial_wilt": "Bacterial Wilt",
    },
    "cabbage": {
        "healthy": "Healthy",
        "black_rot": "Black Rot",
        "mildew": "Downy Mildew",
        "aphids": "Aphid Infestation",
        "club_root": "Club Root",
        "leaf_spot": "Alternaria Leaf Spot",
    },
    "carrot": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "soft_rot": "Soft Rot",
        "powdery_mildew": "Powdery Mildew",
        "root_knot_nematode": "Root Knot Nematode",
    },
    "mango": {
        "healthy": "Healthy",
        "anthracnose": "Anthracnose",
        "powdery_mildew": "Powdery Mildew",
        "black_spot": "Black Spot",
        "fruit_fly": "Fruit Fly Infestation",
        "sooty_mold": "Sooty Mold",
    },
    "cucumber": {
        "healthy": "Healthy",
        "mildew": "Downy Mildew",
        "powdery_mildew": "Powdery Mildew",
        "anthracnose": "Anthracnose",
        "bacterial_wilt": "Bacterial Wilt",
        "cucumber_mosaic": "Cucumber Mosaic Virus",
    },
    "pineapple": {
        "healthy": "Healthy",
        "heart_rot": "Heart Rot",
        "black_rot": "Black Rot",
        "mealybug": "Mealybug Infestation",
        "leaf_spot": "Leaf Spot",
    },
    "cashew": {
        "healthy": "Healthy",
        "anthracnose": "Anthracnose",
        "powdery_mildew": "Powdery Mildew",
        "leaf_spot": "Leaf Spot",
        "stem_borer": "Stem Borer",
        "die_back": "Die Back",
    },
    "coconut": {
        "healthy": "Healthy",
        "lethal_yellowing": "Lethal Yellowing",
        "leaf_spot": "Leaf Spot",
        "bud_rot": "Bud Rot",
        "rhinoceros_beetle": "Rhinoceros Beetle",
    },
    "oil_palm": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "bud_rot": "Bud Rot",
        "blast": "Oil Palm Blast",
        "rhinoceros_beetle": "Rhinoceros Beetle",
        "ganoderma": "Ganoderma Basal Stem Rot",
    },
    "sesame": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "bacterial_blight": "Bacterial Blight",
        "root_rot": "Root Rot",
        "fusarium_wilt": "Fusarium Wilt",
    },
    "fluted_pumpkin": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "powdery_mildew": "Powdery Mildew",
        "mildew": "Downy Mildew",
        "fruit_fly": "Fruit Fly Infestation",
        "aphids": "Aphid Infestation",
    },
    "jute_leaf": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "root_rot": "Root Rot",
        "aphids": "Aphid Infestation",
    },
    "bitter_leaf": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "root_rot": "Root Rot",
        "aphids": "Aphid Infestation",
    },
    "amaranthus": {
        "healthy": "Healthy",
        "leaf_spot": "Leaf Spot",
        "root_rot": "Root Rot",
        "aphids": "Aphid Infestation",
        "mildew": "Downy Mildew",
    },
    "sugarcane": {
        "healthy": "Healthy",
        "red_rot": "Red Rot",
        "smut": "Smut",
        "mosaic": "Sugarcane Mosaic Virus",
        "stem_borer": "Stem Borer",
        "leaf_scald": "Leaf Scald",
    },
    "garlic": {
        "healthy": "Healthy",
        "rust": "Garlic Rust",
        "purple_blotch": "Purple Blotch",
        "neck_rot": "Neck Rot",
        "mildew": "Downy Mildew",
    },
    "green_bean": {
        "healthy": "Healthy",
        "rust": "Bean Rust",
        "anthracnose": "Anthracnose",
        "bacterial_blight": "Bacterial Blight",
        "powdery_mildew": "Powdery Mildew",
        "aphids": "Aphid Infestation",
    },
    "citrus": {
        "healthy": "Healthy",
        "citrus_greening": "Citrus Greening (Haunglongbing)",
        "canker": "Citrus Canker",
        "scab": "Citrus Scab",
        "greasy_spot": "Greasy Spot",
        "melanose": "Melanose",
    },
}

PEST_SIGNATURES = {
    "aphids": ["curled_leaves", "yellowing", "sticky_substance", "small_insects", "sooty_mold"],
    "mealybugs": ["white_cottony", "white_mass", "stunted"],
    "spider_mites": ["webbing", "tiny_spots", "yellow_brown_leaves", "fine_web"],
    "stem_borer": ["tunneled_stem", "dead_heart", "hole_in_stem", "frass"],
    "fruit_borer": ["hole_in_fruit", "frass", "rotting_fruit", "exit_hole"],
    "leaf_miner": ["white_trails", "serpentine_lines", "mines"],
    "thrips": ["silver_leaves", "deformed", "scraping_damage"],
    "caterpillars": ["chewed_leaves", "missing_parts", "caterpillar"],
    "whitefly": ["white_small", "underside_leaves", "yellowing"],
    "beetles": ["holes", "wilting", "beetle"],
    "armyworm": ["window_panels", "skeleton", "armyworm"],
    "grasshoppers": ["chewed_edges", "irregular_holes"],
    "jassid": ["hopper_burn", "curled_leaves", "stunted", "yellowing"],
    "banana_weevil": ["holes_in_pseudostem", "wilting", "tunneled_corm"],
    "fruit_fly": ["rotting_fruit", "maggots", "sting_marks"],
    "mirid_bug": ["black_lesions", "cankers", "die_back"],
    "rhinoceros_beetle": ["v_shaped_cuts", "bore_holes", "damaged_ fronds"],
}


def load_model():
    global model, idx_to_label

    if model is None:
        try:
            model = models.mobilenet_v2(weights=None)
            model.classifier[1] = torch.nn.Sequential(
                torch.nn.Dropout(0.2),
                torch.nn.Linear(model.classifier[1].in_features, 38)
            )
            model.load_state_dict(torch.load(MODEL_PATH, map_location="cpu"))
            model.eval()

            with open(CLASS_INDEX_PATH) as f:
                idx_to_label = json.load(f)
        except Exception as e:
            print("MODEL LOAD ERROR:", str(e))
            model = None


def load_clip():
    global clip_model, clip_processor
    if clip_model is not None:
        return True
    try:
        from transformers import CLIPProcessor, CLIPModel
        clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch16")
        clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch16")
        return True
    except Exception as e:
        print("CLIP LOAD ERROR (falling back to MobileNetV2):", str(e))
        clip_model = None
        clip_processor = None
        return False


def load_resnet():
    global resnet_feature_extractor
    if resnet_feature_extractor is not None:
        return True
    try:
        resnet = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
        resnet = torch.nn.Sequential(*list(resnet.children())[:-1])
        resnet.eval()
        resnet_feature_extractor = resnet
        return True
    except Exception as e:
        print("RESNET LOAD ERROR:", str(e))
        resnet_feature_extractor = None
        return False


transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
])


def analyze_image(image_path: str, crop_type: str = "auto"):
    """
    Three-tier disease/pest detection:
      Tier 1: CLIP zero-shot (broadest crop coverage, needs transformers)
      Tier 2: MobileNetV2 (38 PlantVillage classes)
      Tier 3: Crop-context dictionary fallback

    Returns: { is_healthy, issue_type, name, crop_type, detected_crop, details, treatment, severity }
    """
    clip_result = _detect_with_clip(image_path, crop_type)
    if clip_result:
        return clip_result

    load_model()
    base_result = _detect_with_model(image_path)

    crop_name = crop_type.lower() if crop_type != "auto" else base_result.get("detected_crop", "unknown")

    disease_result = _check_nigerian_diseases(crop_name, base_result)

    return {
        "is_healthy": disease_result["is_healthy"],
        "issue_type": disease_result["issue_type"],
        "name": disease_result["name"],
        "crop_type": crop_name,
        "detected_crop": base_result.get("detected_crop", crop_name),
        "details": disease_result["details"],
        "treatment": disease_result["treatment"],
        "severity": disease_result["severity"],
    }


def _detect_with_clip(image_path: str, crop_type: str):
    """Zero-shot detection using CLIP"""
    if not load_clip():
        return None

    crop_lower = crop_type.lower().strip() if crop_type != "auto" else None
    candidates = []

    if crop_lower and crop_lower in ALL_CROP_DISEASES:
        diseases = ALL_CROP_DISEASES[crop_lower]
        for key, name in diseases.items():
            if key == "healthy":
                candidates.append((key, name, f"a fresh healthy {crop_lower}"))
            else:
                candidates.append((key, name, f"a {crop_lower} plant with {name}, diseased leaves"))
    else:
        for crop_name in ["cassava", "yam", "rice", "maize", "tomato", "groundnut",
                          "plantain", "cocoyam", "onion", "pepper", "okra", "mango"]:
            diseases = ALL_CROP_DISEASES.get(crop_name, {})
            for key, name in diseases.items():
                if key == "healthy":
                    candidates.append((key, name, f"a healthy {crop_name} plant"))
                else:
                    candidates.append((key, name, f"a {crop_name} plant with {name}"))

    if not candidates:
        return None

    try:
        image = Image.open(image_path).convert("RGB")
        texts = [c[2] for c in candidates]
        inputs = clip_processor(text=texts, images=image, return_tensors="pt", padding=True)
        outputs = clip_model(**inputs)
        probs = outputs.logits_per_image.softmax(dim=1)
        best_idx = probs.argmax().item()
        best_prob = probs[0][best_idx].item()

        if best_prob < 0.25:
            return None

        key, name = candidates[best_idx][0], candidates[best_idx][1]
        detected_crop = crop_lower or "unknown"
        is_healthy = (key == "healthy")

        return {
            "is_healthy": is_healthy,
            "issue_type": "healthy" if is_healthy else "disease",
            "name": name,
            "crop_type": detected_crop,
            "detected_crop": detected_crop,
            "details": _get_details(key, name),
            "treatment": _get_treatment(key),
            "severity": _get_severity(key),
        }
    except Exception as e:
        print(f"CLIP detection error: {e}")
        return None


def _detect_with_model(image_path: str):
    """Primary detection using ML model"""
    if model is None:
        return _default_result()

    try:
        img = Image.open(image_path).convert("RGB")
        input_tensor = transform(img).unsqueeze(0)

        with torch.no_grad():
            output = model(input_tensor)
            probs = F.softmax(output, dim=1)
            top_probs, top_indices = probs.topk(3)

            pred_idx = top_indices[0][0].item()
            label = idx_to_label[str(pred_idx)]

        is_healthy = "healthy" in label.lower()
        crop = label.split("___")[0].replace("_", " ").strip()

        return {
            "detected_crop": crop,
            "disease_name": label,
            "is_healthy": is_healthy,
            "alternatives": [
                {"label": idx_to_label[str(top_indices[0][i].item())], "prob": round(top_probs[0][i].item() * 100, 2)}
                for i in range(1, 3)
            ] if not is_healthy else []
        }
    except Exception as e:
        print(f"Model detection error: {e}")
        return _default_result()


def _check_nigerian_diseases(crop: str, ml_result: dict):
    """Check diseases for Nigerian crops"""

    crop_lower = crop.lower().strip()
    diseases = ALL_CROP_DISEASES.get(crop_lower, {})

    if not diseases:
        diseases = ALL_CROP_DISEASES.get("tomato", {})
        crop_lower = "tomato"

    if ml_result.get("is_healthy"):
        return {
            "is_healthy": True,
            "issue_type": "healthy",
            "name": "healthy",
            "details": f"{crop} is healthy",
            "treatment": None,
            "severity": "none",
        }

    ml_disease = ml_result.get("disease_name", "")

    if ml_disease:
        disease_lower = ml_disease.lower()
        if "healthy" not in disease_lower:
            for disease_key, disease_name in diseases.items():
                if disease_key in disease_lower or disease_key in ml_disease.lower():
                    return _build_response(disease_key, disease_name, "disease")

    for disease_key, disease_name in diseases.items():
        if disease_key in ml_disease.lower():
            return _build_response(disease_key, disease_name, "disease")

    return _build_response("unknown", ml_disease, "disease")


def _build_response(key: str, name: str, issue_type: str):
    """Build response with treatment"""
    return {
        "is_healthy": key == "healthy",
        "issue_type": issue_type if key != "healthy" else "healthy",
        "name": name,
        "details": _get_details(key, name),
        "treatment": _get_treatment(key),
        "severity": _get_severity(key),
    }


def _get_details(key: str, name: str):
    """Get additional details"""
    details = {
        "mosaic": "Viral disease spread by insects, causes mottled and distorted leaves",
        "bacterial_blight": "Bacterial infection causing water-soaked lesions and wilting",
        "anthracnose": "Fungal disease causing dark sunken lesions on leaves and fruits",
        "root_rot": "Fungal/bacterial root decay causing wilting and plant death",
        "early_blight": "Fungal disease, target-like spots on older leaves first",
        "late_blight": "Severe fungal disease, spreads fast in wet conditions",
        "powdery_mildew": "White powdery fungal growth on leaf surfaces",
        "rust": "Orange/brown pustules on leaves, reduces photosynthesis",
        "mealybug": "White cottony sap-sucking insect infestation",
        "green_mite": "Tiny mite causing leaf stippling and bronzing",
        "stem_borer": "Insect larvae tunnel inside stems causing dead heart",
        "fruit_borer": "Larvae feeding inside fruits causing internal damage",
        "tuta_absoluta": "Tomato leaf miner, highly destructive to foliage and fruit",
        "whitefly": "Small white insects under leaves, excrete honeydew, spread viruses",
        "spider_mite": "Tiny mites causing yellow stippling and fine webbing",
        "armyworm": "Caterpillars feeding in groups, rapidly defoliating plants",
        "aphids": "Small soft-bodied insects sucking sap, excrete sticky honeydew",
        "leaf_spot": "Fungal/bacterial spots on leaves reducing photosynthetic area",
        "fusarium_wilt": "Soil-borne fungal disease causing yellowing and wilting",
        "bacterial_wilt": "Bacterial disease causing sudden wilting and vascular discoloration",
        "smut": "Fungal disease replacing grain with black spore masses",
        "blast": "Fungal disease causing diamond-shaped lesions on leaves and neck rot",
        "ergot": "Fungal disease producing toxic sclerotia in grain heads",
        "purple_blotch": "Fungal disease causing purple-brown spots on leaves and stalks",
        "black_sigatoka": "Fungal leaf spot disease reducing banana yield significantly",
        "bunchy_top": "Viral disease causing stunted tufted growth in bananas",
        "black_pod": "Fungal disease turning cocoa pods black and rot",
        "witches_broom": "Fungal disease causing abnormal branching in cocoa",
        "cocoa_swollen_shoot": "Viral disease causing swollen stems and reduced yield",
        "mirid_bug": "Sap-sucking insect causing cankers and dieback in cocoa",
        "weevil": "Beetle larvae tunnelling in tubers causing damage",
        "scurf": "Fungal disease causing dark discoloration on tuber surface",
        "lethal_yellowing": "Phytoplasma disease causing yellowing and death in coconut",
        "bud_rot": "Fungal disease destroying growing point of palms",
        "rhinoceros_beetle": "Large beetle boring into palm crowns causing V-cuts",
        "ganoderma": "Basal stem rot fungal disease in oil palm",
        "red_rot": "Fungal disease causing reddening of sugarcane internal tissue",
        "club_root": "Soil-borne disease causing swollen distorted roots in brassicas",
        "soft_rot": "Bacterial breakdown of tissues into soft watery rot",
        "black_rot": "Bacterial/vascular disease causing blackening of veins",
        "citrus_greening": "Bacterial disease causing greening and bitter fruit",
        "canker": "Bacterial disease causing raised corky lesions on fruit/leaves",
        "neck_rot": "Fungal rot at bulb neck region in onions and garlic",
        "rosette": "Viral disease causing stunted rosette growth in groundnut",
        "aflatoxin": "Fungal toxin contamination from improper storage",
        "striga": "Parasitic weed attaching to roots, stunting crop growth",
        "grain_mold": "Fungal infection of grain heads in wet conditions",
        "cucumber_mosaic": "Viral disease causing mottled and distorted leaves",
        "leaf_curl": "Viral disease causing leaf curling and stunting",
        "yellow_vein_mosaic": "Whitefly-transmitted virus causing yellow vein pattern",
        "die_back": "Progressive death of shoots from tips inward",
        "greasy_spot": "Fungal disease causing oily spots on citrus leaves",
        "scab": "Fungal disease causing raised scabby lesions on fruit",
        "jassid": "Leafhopper insect causing hopper burn and leaf yellowing",
        "thrips": "Tiny insects causing silvering and distortion of leaves",
        "banana_weevil": "Weevil larvae tunnelling in corm and pseudostem",
        "fruit_fly": "Flies laying eggs in fruit, larvae cause rotting",
        "sooty_mold": "Black fungal growth on honeydew, blocks photosynthesis",
        "black_scurf": "Fungal sclerotia on tuber surface, reduces quality",
    }
    return details.get(key, f"Disease detected: {name}")


def _get_treatment(key: str):
    """Get treatment recommendation"""
    treatments = {
        "mosaic": "Control insect vectors with insecticide, use resistant varieties, remove and destroy infected plants",
        "bacterial_blight": "Apply copper-based bactericide, improve drainage, practice crop rotation, remove infected debris",
        "anthracnose": "Apply copper-based fungicide, remove and destroy infected plant parts, improve air circulation",
        "root_rot": "Improve soil drainage, apply fungicide drench, practice crop rotation with non-host crops",
        "early_blight": "Apply fungicide (chlorothalonil/mancozeb), remove lower infected leaves, mulch to prevent soil splash",
        "late_blight": "Apply fungicide immediately (metalaxyl/mancozeb), remove and destroy infected plants, avoid overhead irrigation",
        "powdery_mildew": "Apply sulfur or potassium bicarbonate fungicide, improve air circulation, avoid excess nitrogen",
        "rust": "Apply rust-specific fungicide, remove and destroy infected leaves, use resistant varieties",
        "mealybug": "Apply systemic insecticide or neem oil spray, introduce natural predators (ladybugs, lacewings)",
        "green_mite": "Apply miticide (abamectin), maintain regular monitoring, avoid broad-spectrum insecticides that kill predators",
        "stem_borer": "Apply systemic insecticide to stem, remove and destroy affected stems, use biological control (Trichogramma)",
        "fruit_borer": "Apply insecticide at flowering stage, remove and destroy affected fruits, use pheromone traps",
        "tuta_absoluta": "Use pheromone traps for monitoring, apply spinosad or abamectin, practice crop rotation",
        "whitefly": "Apply insecticidal soap or neem oil, use yellow sticky traps, introduce Encarsia wasps",
        "spider_mite": "Apply miticide, increase humidity through overhead irrigation, introduce predatory mites",
        "armyworm": "Apply emamectin benzoate or spinetoram at early stage, monitor fields regularly, use neem extract",
        "aphids": "Apply insecticidal soap or neem oil, introduce ladybugs and lacewings, use reflective mulch",
        "leaf_spot": "Apply copper or chlorothalonil fungicide, improve air circulation, avoid overhead watering",
        "fusarium_wilt": "Use resistant varieties, practice long crop rotation, solarize soil, apply Trichoderma biofungicide",
        "bacterial_wilt": "Remove and destroy infected plants, practice crop rotation, use resistant rootstocks, sterilize tools",
        "smut": "Use certified disease-free seed, treat seed with fungicide, practice crop rotation, remove infected plants",
        "blast": "Use resistant varieties, avoid excess nitrogen, apply tricyclazole or carbendazim fungicide",
        "ergot": "Use clean certified seed, practice deep plowing, rotate with non-host crops, remove infected heads",
        "purple_blotch": "Apply mancozeb or chlorothalonil fungicide, improve air circulation, avoid overhead irrigation",
        "black_sigatoka": "Apply systemic fungicide (triazoles/strobilurins), remove affected leaves, improve spacing",
        "bunchy_top": "Remove and destroy infected plants immediately, control aphid vectors, use virus-free planting material",
        "black_pod": "Regular harvesting to reduce inoculum, apply copper fungicide, improve drainage and pruning",
        "witches_broom": "Prune and destroy affected branches, apply fungicide, use resistant clones",
        "cocoa_swollen_shoot": "Remove infected trees, control mealybug vectors, use certified virus-free planting material",
        "mirid_bug": "Apply insecticide (imidacloprid), provide shade management, regular monitoring",
        "weevil": "Use clean planting material, apply entomopathogenic nematodes, practice crop rotation",
        "scurf": "Use disease-free seed tubers, treat with fungicide before planting, practice crop rotation",
        "lethal_yellowing": "Remove infected palms immediately, apply oxytetracycline injection, control insect vectors",
        "bud_rot": "Remove infected tissue, apply copper fungicide paste, improve drainage, avoid wounding",
        "rhinoceros_beetle": "Use pheromone traps, apply entomopathogenic fungi, maintain field hygiene (remove breeding sites)",
        "ganoderma": "Remove infected palms and treat soil, apply Trichoderma, improve drainage",
        "red_rot": "Use resistant varieties, treat setts with fungicide, avoid ratooning infected fields",
        "club_root": "Apply lime to raise soil pH, improve drainage, use resistant varieties, practice long rotation",
        "soft_rot": "Remove affected tissues, improve drainage, avoid wounding during harvest, cure properly",
        "black_rot": "Use disease-free seed/seedlings, practice crop rotation, apply copper bactericide",
        "citrus_greening": "Remove infected trees, control psyllid vectors with insecticide, use certified disease-free nursery stock",
        "canker": "Apply copper bactericide, prune affected branches, use windbreaks to reduce spread",
        "neck_rot": "Proper curing after harvest, ensure good air circulation during storage, apply fungicide before storage",
        "rosette": "Control aphid vectors with insecticide, use resistant varieties, roguing infected plants",
        "aflatoxin": "Proper drying before storage, use hermetic storage bags, apply Aflasafe biocontrol in field",
        "striga": "Use trap crops (cowpea), apply strigolactone mimics, practice intercropping, hand-pull before flowering",
        "grain_mold": "Harvest at maturity, dry grain thoroughly, improve air circulation in storage",
        "cucumber_mosaic": "Control aphid vectors, use resistant varieties, remove weed hosts, reflective mulch",
        "leaf_curl": "Control whitefly vectors with insecticide, use resistant varieties, remove infected plants",
        "yellow_vein_mosaic": "Control whitefly, use resistant okra varieties, rogue infected plants early",
        "die_back": "Prune affected branches below visible symptoms, apply copper fungicide, improve nutrition",
        "greasy_spot": "Apply copper fungicide in summer, maintain good leaf coverage, improve air circulation",
        "scab": "Apply copper or strobilurin fungicide at petal fall, prune for air circulation",
        "jassid": "Apply systemic insecticide, use resistant varieties, maintain field hygiene",
        "thrips": "Apply spinosad or imidacloprid, use blue sticky traps, reflective mulch",
        "banana_weevil": "Use clean planting material, pare suckers before planting, apply entomopathogenic nematodes",
        "fruit_fly": "Use protein bait sprays, male annihilation technique (MAT), field sanitation, bagging fruits",
        "sooty_mold": "Control sap-sucking insects (aphids/whitefly), wash with mild soap solution",
        "black_scurf": "Use certified disease-free seed potatoes, treat with fungicide, practice crop rotation",
    }
    return treatments.get(key, "Consult local agricultural extension officer for specific treatment recommendations")


def _get_severity(key: str):
    """Get severity level"""
    severe = [
        "late_blight", "citrus_greening", "tuta_absoluta", "armyworm",
        "root_rot", "lethal_yellowing", "cocoa_swollen_shoot", "bunchy_top",
        "fusarium_wilt", "ganoderma", "aflatoxin", "bud_rot"
    ]
    moderate = [
        "early_blight", "powdery_mildew", "mosaic", "bacterial_blight",
        "rust", "anthracnose", "black_sigatoka", "black_pod", "smut",
        "blast", "ergot", "purple_blotch", "red_rot", "club_root",
        "neck_rot", "rosette", "yellow_vein_mosaic", "leaf_curl",
        "die_back", "black_rot", "witches_broom"
    ]

    if key in severe:
        return "high"
    elif key in moderate:
        return "moderate"
    elif key == "healthy":
        return "none"
    return "low"


def _default_result():
    return {
        "detected_crop": "unknown",
        "disease_name": "",
        "is_healthy": True,
        "alternatives": []
    }


def get_supported():
    """List all supported crops"""
    return {
        "crops": list(ALL_CROP_DISEASES.keys()),
        "total": len(ALL_CROP_DISEASES),
    }
