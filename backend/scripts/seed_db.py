"""
Generate deterministic, realistic seed SQL (database/003_seed_data.sql) and optionally
execute directly against DATABASE_URL or Supabase MCP.
"""
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import random
import uuid

from app.core.security import hash_password

NAMESPACE = uuid.UUID("7e4c1b8a-9c2d-4f12-a8a1-334455667788")


def det_uuid(key: str) -> str:
    return str(uuid.uuid5(NAMESPACE, key))


def sql_str(val) -> str:
    if val is None:
        return "NULL"
    s = str(val).replace("'", "''")
    return f"'{s}'"


def sql_json(obj) -> str:
    s = json.dumps(obj).replace("'", "''")
    return f"'{s}'::jsonb"


def sql_text_array(items) -> str:
    escaped = ", ".join(sql_str(x) for x in items)
    return f"ARRAY[{escaped}]::text[]"


def build_seed_sql() -> str:
    rng = random.Random(2026)
    lines = [
        "-- BimaRakshak AI Seed Data",
        "-- Idempotent / Truncate-free insert with ON CONFLICT DO NOTHING",
        "BEGIN;",
    ]

    # 1. Insurers
    insurers = [
        {
            "id": det_uuid("insurer-agrisure"),
            "name": "AgriSure General Insurance",
            "code": "AGRISURE",
            "reg": "IRDAI/AGRI/2021/104",
            "email": "claims@agrisure.in",
            "phone": "+91-1800-202-4411",
            "hq": "Mumbai, Maharashtra",
            "csr": 94.80,
            "rating": 4.70,
        },
        {
            "id": det_uuid("insurer-kisanshield"),
            "name": "KisanShield Crop Care",
            "code": "KISANSHIELD",
            "reg": "IRDAI/KISAN/2022/218",
            "email": "support@kisanshield.in",
            "phone": "+91-1800-303-5522",
            "hq": "Bhubaneswar, Odisha",
            "csr": 92.40,
            "rating": 4.50,
        },
        {
            "id": det_uuid("insurer-bharatcrop"),
            "name": "BharatCrop Insurance",
            "code": "BHARATCROP",
            "reg": "IRDAI/BHRT/2020/089",
            "email": "care@bharatcrop.in",
            "phone": "+91-1800-404-6633",
            "hq": "Pune, Maharashtra",
            "csr": 90.60,
            "rating": 4.35,
        },
    ]

    for ins in insurers:
        lines.append(
            f"INSERT INTO public.insurers (id, name, code, registration_no, contact_email, contact_phone, headquarters, claim_settlement_ratio, rating, status) "
            f"VALUES ({sql_str(ins['id'])}, {sql_str(ins['name'])}, {sql_str(ins['code'])}, {sql_str(ins['reg'])}, "
            f"{sql_str(ins['email'])}, {sql_str(ins['phone'])}, {sql_str(ins['hq'])}, {ins['csr']}, {ins['rating']}, 'ACTIVE') "
            f"ON CONFLICT (code) DO NOTHING;"
        )

    # Pre-compute password hashes once (fast!)
    admin_hash = hash_password("Admin@123")
    staff_hash = hash_password("Demo@123")
    farmer_hash = hash_password("Farmer@123")

    # 2. Platform Admin & Insurer Staff
    platform_admin_id = det_uuid("user-platform-admin")
    lines.append(
        f"INSERT INTO public.users (id, email, phone, full_name, password_hash, role, preferred_language, state) "
        f"VALUES ({sql_str(platform_admin_id)}, 'admin@bimarakshak.in', '9000000001', 'Ananya Deshmukh', {sql_str(admin_hash)}, 'PLATFORM_ADMIN', 'en', 'Maharashtra') "
        f"ON CONFLICT (email) DO NOTHING;"
    )

    staff_accounts = []
    for idx, ins in enumerate(insurers):
        slug = ins["code"].lower()
        for role, label, p_suffix in [
            ("INSURER_ADMIN", "Admin", f"1{idx}"),
            ("INSURER_OFFICER", "Claims Officer", f"2{idx}"),
            ("INVESTIGATOR", "Field Investigator", f"3{idx}"),
        ]:
            uid = det_uuid(f"staff-{slug}-{role}")
            email = f"{role.lower().replace('insurer_', '')}@{slug}.in"
            phone = f"91000000{p_suffix}"
            name_prefix = ["Rajesh Kulkarni", "Subhashree Patnaik", "Vikramaditya Rao"][idx]
            full_name = f"{name_prefix} ({label})"
            staff_accounts.append({"id": uid, "role": role, "insurer_id": ins["id"], "email": email})
            lines.append(
                f"INSERT INTO public.users (id, email, phone, full_name, password_hash, role, insurer_id, preferred_language) "
                f"VALUES ({sql_str(uid)}, {sql_str(email)}, {sql_str(phone)}, {sql_str(full_name)}, {sql_str(staff_hash)}, {sql_str(role)}, {sql_str(ins['id'])}, 'en') "
                f"ON CONFLICT (email) DO NOTHING;"
            )

    # 3. 20 Demo Farmers
    farmer_seeds = [
        ("Ramesh Chandra Das", "9876543210", "en", "Salipur", "Cuttack", "Odisha", 20.4792, 86.1108, "Paddy", "KHARIF", 1.8),
        ("Sita Devi Mohanty", "9876543211", "or", "Nimapada", "Puri", "Odisha", 19.8654, 86.0085, "Paddy", "KHARIF", 1.2),
        ("Mahesh Patil", "9876543212", "hi", "Baramati", "Pune", "Maharashtra", 18.1516, 74.5768, "Sugarcane", "KHARIF", 3.5),
        ("Sunita Pawar", "9876543213", "hi", "Niphad", "Nashik", "Maharashtra", 20.0751, 74.1045, "Soybean", "KHARIF", 2.1),
        ("Harpreet Singh Gill", "9876543214", "en", "Jagraon", "Ludhiana", "Punjab", 30.7885, 75.4737, "Wheat", "RABI", 4.5),
        ("Kailash Verma", "9876543215", "hi", "Sehore", "Sehore", "Madhya Pradesh", 23.2030, 77.0844, "Soybean", "KHARIF", 2.8),
        ("Laxmi Narayan Swain", "9876543216", "or", "Pipili", "Puri", "Odisha", 20.1112, 85.8331, "Paddy", "KHARIF", 0.9),
        ("Govind Yadav", "9876543217", "hi", "Barabanki", "Barabanki", "Uttar Pradesh", 26.9248, 81.1865, "Wheat", "RABI", 1.5),
        ("Prakash Naik", "9876543218", "or", "Bargarh", "Bargarh", "Odisha", 21.3350, 83.6186, "Paddy", "KHARIF", 2.4),
        ("Meena Kumari", "9876543219", "hi", "Hajipur", "Vaishali", "Bihar", 25.6858, 85.2146, "Maize", "KHARIF", 1.1),
        ("Bikash Jena", "9876543220", "or", "Kendrapara", "Kendrapara", "Odisha", 20.4998, 86.4167, "Paddy", "KHARIF", 0.75),
        ("Dattatray Shinde", "9876543221", "hi", "Parbhani", "Parbhani", "Maharashtra", 19.2608, 76.7748, "Cotton", "KHARIF", 3.2),
        ("Savita Devi", "9876543222", "hi", "Alwar", "Alwar", "Rajasthan", 27.5530, 76.6346, "Mustard", "RABI", 2.0),
        ("Narendra Rout", "9876543223", "or", "Bhadrak", "Bhadrak", "Odisha", 21.0574, 86.4963, "Paddy", "KHARIF", 1.4),
        ("Anil Deshpande", "9876543224", "en", "Amravati", "Amravati", "Maharashtra", 20.9320, 77.7523, "Cotton", "KHARIF", 4.0),
        ("Kamleshwar Sahu", "9876543225", "hi", "Dhamtari", "Dhamtari", "Chhattisgarh", 20.7072, 81.5498, "Paddy", "KHARIF", 1.6),
        ("Ranjita Panda", "9876543226", "or", "Balasore", "Balasore", "Odisha", 21.4934, 86.9135, "Groundnut", "RABI", 0.8),
        ("Suresh Choudhary", "9876543227", "hi", "Sikar", "Sikar", "Rajasthan", 27.6094, 75.1398, "Pulses", "KHARIF", 2.2),
        ("Balwinder Kaur", "9876543228", "en", "Moga", "Moga", "Punjab", 30.8230, 75.1743, "Wheat", "RABI", 3.8),
        ("Tukaram Jadhav", "9876543229", "hi", "Beed", "Beed", "Maharashtra", 18.9891, 75.7601, "Soybean", "KHARIF", 1.3),
    ]

    farmers = []
    farms = []
    for idx, f in enumerate(farmer_seeds):
        name, phone, lang, village, district, state, lat, lon, crop, season, acres = f
        uid = det_uuid(f"farmer-{phone}")
        fid = det_uuid(f"farm-{phone}-1")
        farmers.append({"id": uid, "name": name, "phone": phone, "village": village, "district": district, "state": state})
        farms.append({
            "id": fid, "farmer_id": uid, "name": f"{village} Plot #{idx+1}", "acres": acres,
            "khasra": f"KH-{200+idx}/{idx%5 + 1}", "crop": crop, "season": season,
            "village": village, "district": district, "state": state, "lat": lat, "lon": lon
        })
        lines.append(
            f"INSERT INTO public.users (id, phone, full_name, password_hash, role, preferred_language, village, district, state, aadhaar_last4, bank_account_last4, ifsc_code) "
            f"VALUES ({sql_str(uid)}, {sql_str(phone)}, {sql_str(name)}, {sql_str(farmer_hash)}, 'FARMER', {sql_str(lang)}, {sql_str(village)}, {sql_str(district)}, {sql_str(state)}, "
            f"{sql_str(f'{4100+idx}')}, {sql_str(f'{8800+idx}')}, 'SBIN0001234') "
            f"ON CONFLICT (phone) DO NOTHING;"
        )
        lines.append(
            f"INSERT INTO public.farms (id, farmer_id, farm_name, land_area_acres, survey_khasra_no, crop_type, season, village, district, state, latitude, longitude, irrigation_type, soil_type) "
            f"VALUES ({sql_str(fid)}, {sql_str(uid)}, {sql_str(farms[-1]['name'])}, {acres}, {sql_str(farms[-1]['khasra'])}, {sql_str(crop)}, {sql_str(season)}, "
            f"{sql_str(village)}, {sql_str(district)}, {sql_str(state)}, {lat}, {lon}, 'Canal & Rainfed', 'Alluvial') "
            f"ON CONFLICT (id) DO NOTHING;"
        )

    # 4. 10 Policies (5 Micro-Insurance + 5 Comprehensive) across 3 insurers
    policies_data = [
        ("AgriSure Micro-Shield Paddy", "AGRI-MICRO-PAD", insurers[0]["id"], True, ["Paddy", "Maize", "Pulses"], "KHARIF", 0.25, 3.0, 180, 22000, 10, 0, 1.0, 140,
         {"perils": ["Flood", "Unseasonal Rain", "Cyclone", "Drought"], "partial_damage": True, "satellite_trigger": True},
         ["Intentional damage", "War or nuclear risk"]),
        ("AgriSure Suraksha Comprehensive", "AGRI-COMP-ALL", insurers[0]["id"], False, ["Paddy", "Wheat", "Soybean", "Cotton", "Sugarcane"], "ALL", 1.0, 50.0, 620, 48000, 15, 5, 1.0, 180,
         {"perils": ["Flood", "Drought", "Hailstorm", "Pest", "Cyclone"], "partial_damage": True, "post_harvest_days": 14},
         ["Negligence without pest control", "Wild animal damage"]),
        ("AgriSure Rabi Gehu Plus", "AGRI-RABI-WHT", insurers[0]["id"], False, ["Wheat", "Mustard", "Groundnut"], "RABI", 0.5, 30.0, 490, 40000, 15, 5, 1.0, 150,
         {"perils": ["Hailstorm", "Unseasonal Rain", "Frost", "Disease"], "partial_damage": True},
         ["Flooding from canal breach"]),
        ("KisanShield Laghu Bima (Micro)", "KISAN-MICRO-01", insurers[1]["id"], True, ["Paddy", "Groundnut", "Pulses", "Maize"], "ALL", 0.25, 2.5, 145, 18000, 10, 0, 1.0, 120,
         {"perils": ["Cyclone", "Flood", "Drought", "Unseasonal Rain"], "partial_damage": True, "instant_ai_triage": True},
         ["Pre-existing crop disease before enrollment"]),
        ("KisanShield Coastal Cyclone Cover", "KISAN-CYC-02", insurers[1]["id"], True, ["Paddy", "Groundnut", "Vegetables"], "KHARIF", 0.25, 4.0, 240, 28000, 12, 2.5, 1.0, 150,
         {"perils": ["Cyclone", "Flood", "Heavy Rain", "Storm Surge"], "partial_damage": True},
         ["Drought stress outside coastal belt"]),
        ("KisanShield Samriddhi Kharif", "KISAN-KHF-03", insurers[1]["id"], False, ["Paddy", "Soybean", "Cotton"], "KHARIF", 1.0, 40.0, 560, 44000, 15, 5, 1.0, 165,
         {"perils": ["Flood", "Drought", "Pest", "Disease"], "partial_damage": True},
         ["Fire due to stubble burning"]),
        ("KisanShield Rabi Micro-Protect", "KISAN-MICRO-RABI", insurers[1]["id"], True, ["Wheat", "Mustard", "Pulses", "Groundnut"], "RABI", 0.25, 3.0, 165, 20000, 10, 0, 1.0, 130,
         {"perils": ["Hailstorm", "Unseasonal Rain", "Drought"], "partial_damage": True},
         ["Sowing outside notified window"]),
        ("BharatCrop Gramin Micro-Cover", "BHRT-MICRO-01", insurers[2]["id"], True, ["Paddy", "Soybean", "Cotton", "Maize", "Pulses"], "ALL", 0.25, 3.5, 210, 25000, 12, 2, 1.0, 145,
         {"perils": ["Flood", "Drought", "Hailstorm", "Unseasonal Rain"], "partial_damage": True},
         ["Losses after harvest storage"]),
        ("BharatCrop Kapas & Soy Shield", "BHRT-KAPAS-02", insurers[2]["id"], False, ["Cotton", "Soybean", "Sugarcane"], "KHARIF", 1.0, 50.0, 690, 52000, 15, 5, 1.0, 180,
         {"perils": ["Bollworm Pest", "Unseasonal Rain", "Drought", "Flood"], "partial_damage": True},
         ["Unapproved seed varieties"]),
        ("BharatCrop Krishi MahaSuraksha", "BHRT-MAHA-03", insurers[2]["id"], False, ["Wheat", "Paddy", "Sugarcane", "Cotton"], "ALL", 1.0, 50.0, 740, 60000, 20, 5, 1.0, 210,
         {"perils": ["Flood", "Drought", "Cyclone", "Hailstorm", "Fire"], "partial_damage": True},
         ["Land ownership dispute"]),
    ]

    policies = []
    for p in policies_data:
        pid = det_uuid(f"policy-{p[1]}")
        policies.append({
            "id": pid, "name": p[0], "code": p[1], "insurer_id": p[2], "is_micro": p[3],
            "crops": p[4], "season": p[5], "min_area": p[6], "max_area": p[7],
            "premium": p[8], "sum_insured": p[9], "min_thresh": p[10], "deductible": p[11],
            "factor": p[12], "duration": p[13], "cov": p[14], "excl": p[15]
        })
        lines.append(
            f"INSERT INTO public.policies (id, insurer_id, name, code, description, is_micro_insurance, crop_types, season, min_area_acres, max_area_acres, premium_per_acre, sum_insured_per_acre, coverage_details, exclusions, min_damage_threshold_pct, deductible_pct, policy_factor, duration_days, status) "
            f"VALUES ({sql_str(pid)}, {sql_str(p[2])}, {sql_str(p[0])}, {sql_str(p[1])}, {sql_str(f'{p[0]} offering proportional crop damage cover.')}, "
            f"{'true' if p[3] else 'false'}, {sql_text_array(p[4])}, {sql_str(p[5])}, {p[6]}, {p[7]}, {p[8]}, {p[9]}, "
            f"{sql_json(p[14])}, {sql_text_array(p[15])}, {p[10]}, {p[11]}, {p[12]}, {p[13]}, 'PUBLISHED') "
            f"ON CONFLICT (code) DO NOTHING;"
        )

    # 5. Farmer Policies (28 enrollments across insurers)
    fps = []
    today = date.today()
    for i in range(28):
        farm = farms[i % len(farms)]
        # Pick compatible policy or micro policy
        pol = policies[(i * 3) % len(policies)]
        area = min(float(farm["acres"]), float(pol["max_area"]))
        area = max(area, float(pol["min_area"]))
        area = round(area, 2)
        prem = round(area * pol["premium"], 2)
        si = round(area * pol["sum_insured"], 2)
        start_dt = today - timedelta(days=rng.randint(25, 95))
        if i in (22, 23):
            # Recent policy for suspicious quick claim test
            start_dt = today - timedelta(days=5)
        end_dt = start_dt + timedelta(days=pol["duration"])
        fp_id = det_uuid(f"fp-{i}")
        pol_num = f"BRP-2026-{1001 + i}"
        txn_ref = f"PAY-SEED-{2001 + i}"
        fps.append({
            "id": fp_id, "pol_num": pol_num, "farmer_id": farm["farmer_id"],
            "farm_id": farm["id"], "policy_id": pol["id"], "insurer_id": pol["insurer_id"],
            "si": si, "min_thresh": pol["min_thresh"], "deductible": pol["deductible"],
            "start_date": start_dt, "lat": farm["lat"], "lon": farm["lon"], "crop": farm["crop"]
        })
        lines.append(
            f"INSERT INTO public.farmer_policies (id, policy_number, farmer_id, farm_id, policy_id, insurer_id, area_insured_acres, premium_paid, sum_insured, start_date, end_date, payment_reference, status) "
            f"VALUES ({sql_str(fp_id)}, {sql_str(pol_num)}, {sql_str(farm['farmer_id'])}, {sql_str(farm['id'])}, {sql_str(pol['id'])}, {sql_str(pol['insurer_id'])}, "
            f"{area}, {prem}, {si}, {sql_str(start_dt.isoformat())}, {sql_str(end_dt.isoformat())}, {sql_str(txn_ref)}, 'ACTIVE') "
            f"ON CONFLICT (policy_number) DO NOTHING;"
        )
        lines.append(
            f"INSERT INTO public.payments (id, transaction_ref, farmer_id, insurer_id, farmer_policy_id, payment_type, amount, payment_method, status) "
            f"VALUES ({sql_str(det_uuid(f'pay-prem-{i}'))}, {sql_str(txn_ref)}, {sql_str(farm['farmer_id'])}, {sql_str(pol['insurer_id'])}, {sql_str(fp_id)}, 'PREMIUM', {prem}, 'UPI', 'SUCCESS') "
            f"ON CONFLICT (transaction_ref) DO NOTHING;"
        )

    # 6. 40 Claims (mix of genuine & suspicious/fraudulent)
    causes = ["FLOOD", "DROUGHT", "HAILSTORM", "CYCLONE", "PEST", "UNSEASONAL_RAIN"]
    dup_hash = hashlib.sha256(b"duplicate-evidence-sample-image").hexdigest()

    for idx in range(40):
        fp = fps[idx % len(fps)]
        is_suspicious = idx >= 30  # 10 suspicious/high-risk claims out of 40
        cause = causes[idx % len(causes)]
        inc_date = today - timedelta(days=rng.randint(2, 22))
        claim_id = det_uuid(f"claim-{idx}")
        claim_num = f"CLM-2026-{3001 + idx}"

        if is_suspicious:
            claimed_pct = round(rng.uniform(72, 96), 1)
            assessed_pct = round(rng.uniform(18, 36), 1)
            fraud_score = round(rng.uniform(68, 94), 2)
            risk_level = "CRITICAL" if fraud_score >= 80 else "HIGH"
            rep_lat = round(fp["lat"] + rng.uniform(0.08, 0.25), 6)
            rep_lon = round(fp["lon"] + rng.uniform(0.08, 0.25), 6)
            status_val = ["SUBMITTED", "INVESTIGATION", "UNDER_REVIEW", "REJECTED"][idx % 4]
            fraud_reasons = [
                {
                    "feature": "location_distance_km",
                    "label": "GPS Distance From Registered Farm",
                    "impact_score": 26.4,
                    "direction": "HIGH_RISK",
                    "explanation": "Claim GPS pin deviates >12 km from registered Khasra plot coordinates.",
                },
                {
                    "feature": "weather_severity_score",
                    "label": "Weather Severity Alignment",
                    "impact_score": 21.8,
                    "direction": "HIGH_RISK",
                    "explanation": f"Claimed {claimed_pct}% damage conflicts with mild local weather severity.",
                },
            ]
            if idx % 2 == 0:
                fraud_reasons.insert(0, {
                    "feature": "duplicate_image_match",
                    "label": "Duplicate Evidence Image Hash",
                    "impact_score": 31.2,
                    "direction": "HIGH_RISK",
                    "explanation": "Uploaded photo SHA-256 hash matches an earlier submitted claim.",
                })
        else:
            claimed_pct = round(rng.uniform(22, 68), 1)
            assessed_pct = round(max(15.0, claimed_pct + rng.uniform(-5, 4)), 1)
            fraud_score = round(rng.uniform(6, 34), 2)
            risk_level = "MEDIUM" if fraud_score >= 30 else "LOW"
            rep_lat = round(fp["lat"] + rng.uniform(-0.002, 0.002), 6)
            rep_lon = round(fp["lon"] + rng.uniform(-0.002, 0.002), 6)
            status_val = ["PAID", "APPROVED", "UNDER_REVIEW", "SUBMITTED", "PAID"][idx % 5]
            fraud_reasons = [
                {
                    "feature": "weather_severity_score",
                    "label": "Weather & Location Consistency",
                    "impact_score": 5.2,
                    "direction": "LOW_RISK",
                    "explanation": "GPS coordinates, satellite NDVI drop, and weather telemetry align.",
                }
            ]

        claimed_amt = round(fp["si"] * (claimed_pct / 100.0), 2)
        gross = fp["si"] * (assessed_pct / 100.0)
        deduct = fp["si"] * (fp["deductible"] / 100.0)
        rec_payout = round(max(0.0, gross - deduct), 2)
        approved_payout = rec_payout if status_val in ("APPROVED", "PAID") else (0.0 if status_val == "REJECTED" else None)

        weather_snap = {
            "source": "agro-weather-telemetry",
            "temperature_c": 29.4 if cause != "DROUGHT" else 40.2,
            "rainfall_mm_7d": 92.4 if cause in ("FLOOD", "CYCLONE", "UNSEASONAL_RAIN") else 11.2,
            "windspeed_kmh": 54.0 if cause == "CYCLONE" else 18.5,
            "severity_score": 0.24 if is_suspicious else 0.74,
            "advisory": "Matched meteorological record" if not is_suspicious else "No severe weather event recorded",
        }
        ndvi_val = round(0.62 if is_suspicious else 0.31, 3)
        damage_json = {
            "estimated_damage_pct": assessed_pct,
            "confidence": 0.85,
            "severity_band": "SEVERE" if assessed_pct >= 45 else "MODERATE",
            "breakdown": {
                "image_damage_pct": assessed_pct,
                "green_pixel_ratio": round(1 - (assessed_pct / 120.0), 3),
                "ndvi_score": ndvi_val,
                "weather_severity_score": weather_snap["severity_score"],
            },
        }
        inv_id = None
        officer_id = None
        for st in staff_accounts:
            if st["insurer_id"] == fp["insurer_id"] and st["role"] == "INVESTIGATOR":
                inv_id = st["id"]
            if st["insurer_id"] == fp["insurer_id"] and st["role"] == "INSURER_OFFICER":
                officer_id = st["id"]

        assigned_inv = inv_id if status_val == "INVESTIGATION" else None
        dec_by = officer_id if status_val in ("APPROVED", "PAID", "REJECTED") else None
        dec_reason = (
            "Verified field evidence and NDVI drop; proportional payout approved."
            if status_val in ("APPROVED", "PAID")
            else ("Rejected due to location/evidence inconsistency." if status_val == "REJECTED" else None)
        )
        settle_ref = f"DBT-2026-{4001 + idx}" if status_val == "PAID" else None
        settle_at = "now()" if status_val == "PAID" else "NULL"

        crop_label = fp["crop"]
        desc_text = f"Crop damage due to {cause.lower()} on {crop_label} plot."
        lines.append(
            f"INSERT INTO public.claims (id, claim_number, farmer_policy_id, farmer_id, farm_id, insurer_id, damage_cause, incident_date, description, reported_latitude, reported_longitude, claimed_damage_pct, claimed_amount, assessed_damage_pct, recommended_payout, approved_payout, status, ai_recommendation, damage_assessment_json, fraud_score, fraud_risk_level, fraud_reasons, weather_snapshot, ndvi_score, assigned_investigator_id, decision_by, decision_reason, settlement_reference, settled_at) "
            f"VALUES ({sql_str(claim_id)}, {sql_str(claim_num)}, {sql_str(fp['id'])}, {sql_str(fp['farmer_id'])}, {sql_str(fp['farm_id'])}, {sql_str(fp['insurer_id'])}, "
            f"{sql_str(cause)}, {sql_str(inc_date.isoformat())}, {sql_str(desc_text)}, "
            f"{rep_lat}, {rep_lon}, {claimed_pct}, {claimed_amt}, {assessed_pct}, {rec_payout}, "
            f"{approved_payout if approved_payout is not None else 'NULL'}, {sql_str(status_val)}, "
            f"{sql_str(f'AI estimates {assessed_pct}% damage. Risk: {risk_level}. Officer decision required.')}, "
            f"{sql_json(damage_json)}, {fraud_score}, {sql_str(risk_level)}, {sql_json(fraud_reasons)}, "
            f"{sql_json(weather_snap)}, {ndvi_val}, {sql_str(assigned_inv)}, {sql_str(dec_by)}, {sql_str(dec_reason)}, "
            f"{sql_str(settle_ref)}, {settle_at}) "
            f"ON CONFLICT (claim_number) DO NOTHING;"
        )

        # Evidence row
        ev_hash = dup_hash if (is_suspicious and idx % 2 == 0) else hashlib.sha256(f"ev-{idx}".encode()).hexdigest()
        lines.append(
            f"INSERT INTO public.claim_evidence (id, claim_id, insurer_id, uploaded_by, file_name, file_type, file_url, sha256_hash, is_duplicate_hash, green_pixel_ratio) "
            f"VALUES ({sql_str(det_uuid(f'ev-{idx}'))}, {sql_str(claim_id)}, {sql_str(fp['insurer_id'])}, {sql_str(fp['farmer_id'])}, "
            f"{sql_str(f'field_photo_{idx+1}.jpg')}, 'image/jpeg', 'https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=800&q=60', "
            f"{sql_str(ev_hash)}, {'true' if (is_suspicious and idx % 2 == 0) else 'false'}, {round(1 - assessed_pct/120.0, 4)}) "
            f"ON CONFLICT (id) DO NOTHING;"
        )

        # History row
        lines.append(
            f"INSERT INTO public.claim_status_history (id, claim_id, insurer_id, from_status, to_status, changed_by, note) "
            f"VALUES ({sql_str(det_uuid(f'hist-{idx}'))}, {sql_str(claim_id)}, {sql_str(fp['insurer_id'])}, 'SUBMITTED', {sql_str(status_val)}, "
            f"{sql_str(dec_by or fp['farmer_id'])}, {sql_str(dec_reason or 'Initial AI triage & claim intake completed.')}) "
            f"ON CONFLICT (id) DO NOTHING;"
        )

        if status_val == "PAID":
            lines.append(
                f"INSERT INTO public.payments (id, transaction_ref, farmer_id, insurer_id, farmer_policy_id, claim_id, payment_type, amount, payment_method, status) "
                f"VALUES ({sql_str(det_uuid(f'pay-out-{idx}'))}, {sql_str(settle_ref)}, {sql_str(fp['farmer_id'])}, {sql_str(fp['insurer_id'])}, {sql_str(fp['id'])}, {sql_str(claim_id)}, 'PAYOUT', {rec_payout}, 'DBT_BANK', 'SUCCESS') "
                f"ON CONFLICT (transaction_ref) DO NOTHING;"
            )

    # 7. Broadcast Notifications, Complaints & Integration Settings
    lines.append(
        f"INSERT INTO public.notifications (id, user_id, category, title, message, severity) VALUES "
        f"({sql_str(det_uuid('notif-1'))}, NULL, 'WEATHER_ALERT', 'Bay of Bengal Depression Advisory', 'Coastal Odisha & Andhra districts may witness 75-110mm rainfall over 48 hours. Document drainage & crop status.', 'WARNING'), "
        f"({sql_str(det_uuid('notif-2'))}, NULL, 'SCAM_AWARENESS', 'Zero-Commission DBT Guarantee', 'Do not pay middlemen or share OTP/UPI PIN for crop insurance payouts. Report suspicious calls via Grievances.', 'INFO') "
        f"ON CONFLICT (id) DO NOTHING;"
    )

    lines.append(
        f"INSERT INTO public.complaints (id, ticket_number, farmer_id, insurer_id, category, subject, description, status) VALUES "
        f"({sql_str(det_uuid('comp-1'))}, 'GRV-2026-101', {sql_str(farmers[0]['id'])}, {sql_str(insurers[0]['id'])}, 'CLAIM_DELAY', 'Requesting status update on paddy flood assessment', 'Submitted flood photos 5 days ago; awaiting officer verification.', 'IN_PROGRESS'), "
        f"({sql_str(det_uuid('comp-2'))}, 'GRV-2026-102', {sql_str(farmers[1]['id'])}, {sql_str(insurers[1]['id'])}, 'FRAUD_REPORT', 'Caller asked for OTP claiming claim release fee', 'Received suspicious call from +91-9999900000 asking for ₹500 processing fee.', 'OPEN') "
        f"ON CONFLICT (ticket_number) DO NOTHING;"
    )

    integrations = [
        ("weather_open_meteo", "Open-Meteo Agro Telemetry", "WEATHER", {"base_url": "https://api.open-meteo.com/v1/forecast", "fallback_enabled": True}),
        ("satellite_sentinel2", "Sentinel-2 NDVI Provider (Pluggable)", "SATELLITE", {"mode": "mock_sentinel", "resolution_m": 10}),
        ("payment_dbt_upi", "NPCI DBT & UPI Gateway", "PAYMENT", {"mode": "sandbox", "settlement_rail": "NACH_DBT"}),
        ("ai_damage_cv", "BimaRakshak Vision + XGBoost Fraud Engine", "AI_LLM", {"cv_model": "GreenPixelExG-v1", "fraud_model": "XGBoost+IsoForest"}),
        ("sms_otp_gateway", "NIC / TRAI DLT OTP Gateway", "SMS_OTP", {"mode": "demo_mock", "demo_otp": "123456"}),
    ]
    for key, prov, cat, cfg in integrations:
        lines.append(
            f"INSERT INTO public.integration_settings (id, key, provider_name, category, config, is_enabled, updated_by) "
            f"VALUES ({sql_str(det_uuid(f'int-{key}'))}, {sql_str(key)}, {sql_str(prov)}, {sql_str(cat)}, {sql_json(cfg)}, true, {sql_str(platform_admin_id)}) "
            f"ON CONFLICT (key) DO NOTHING;"
        )

    lines.append("COMMIT;")
    return "\n".join(lines)


def main() -> None:
    import argparse
    import asyncio
    import asyncpg
    from app.core.config import get_settings

    parser = argparse.ArgumentParser(description="Generate and optionally apply BimaRakshak AI seed data.")
    parser.add_argument("--apply", action="store_true", help="Apply database/003_seed_data.sql directly to DATABASE_URL")
    args = parser.parse_args()

    sql_text = build_seed_sql()
    out_path = Path(__file__).resolve().parents[2] / "database" / "003_seed_data.sql"
    out_path.write_text(sql_text, encoding="utf-8")
    print(f"Wrote seed SQL to {out_path} ({len(sql_text)} bytes)")

    if args.apply:
        db_url = get_settings().DATABASE_URL
        if not db_url:
            raise RuntimeError("DATABASE_URL is not configured in backend/.env")
        pg_url = db_url.replace("postgresql+asyncpg://", "postgresql://", 1)

        async def _apply():
            conn = await asyncpg.connect(pg_url)
            try:
                await conn.execute(sql_text)
                cnt = await conn.fetchval("SELECT count(*) FROM public.users")
                print(f"Applied seed SQL to Supabase PostgreSQL (total users: {cnt})")
            finally:
                await conn.close()

        asyncio.run(_apply())


if __name__ == "__main__":
    main()
