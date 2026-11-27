"""Readable names and body-system groups for the 200 chief complaint flags.

The raw columns are lower-case words run together (`cc_headache-newonsetornewsymptoms`).
Labels here are written out by hand so they can go straight into case text.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

PREFIX = "cc_"

COMPLAINTS_BY_SYSTEM = {
    "Cardiovascular": {
        "chestpain": "Chest pain",
        "chesttightness": "Chest tightness",
        "palpitations": "Palpitations",
        "tachycardia": "Tachycardia",
        "rapidheartrate": "Rapid heart rate",
        "irregularheartbeat": "Irregular heartbeat",
        "hypertension": "High blood pressure",
        "hypotension": "Low blood pressure",
        "cardiacarrest": "Cardiac arrest",
        "syncope": "Fainting (syncope)",
        "nearsyncope": "Near fainting",
        "edema": "Swelling (edema)",
        "legswelling": "Leg swelling",
    },
    "Respiratory": {
        "shortnessofbreath": "Shortness of breath",
        "breathingdifficulty": "Difficulty breathing",
        "dyspnea": "Breathlessness (dyspnea)",
        "respiratorydistress": "Respiratory distress",
        "breathingproblem": "Breathing problem",
        "wheezing": "Wheezing",
        "asthma": "Asthma",
        "cough": "Cough",
        "hemoptysis": "Coughing up blood",
        "uri": "Upper respiratory infection",
        "coldlikesymptoms": "Cold-like symptoms",
        "influenza": "Flu",
        "nasalcongestion": "Nasal congestion",
        "sinusproblem": "Sinus problem",
    },
    "Neurological": {
        "headache": "Headache",
        "headache-newonsetornewsymptoms": "Headache, new onset or new symptoms",
        "headache-recurrentorknowndxmigraines": "Headache, recurrent or known migraines",
        "headachere-evaluation": "Headache, re-evaluation",
        "migraine": "Migraine",
        "dizziness": "Dizziness",
        "alteredmentalstatus": "Altered mental status",
        "confusion": "Confusion",
        "lethargy": "Lethargy",
        "unresponsive": "Unresponsive",
        "lossofconsciousness": "Loss of consciousness",
        "seizure-newonset": "Seizure, new onset",
        "seizure-priorhxof": "Seizure, known seizure history",
        "seizures": "Seizures",
        "strokealert": "Stroke alert",
        "numbness": "Numbness",
        "extremityweakness": "Weakness in an arm or leg",
        "weakness": "Weakness",
        "neurologicproblem": "Neurological problem",
    },
    "Gastrointestinal": {
        "abdominalpain": "Abdominal pain",
        "abdominalcramping": "Abdominal cramping",
        "abdominaldistention": "Abdominal swelling",
        "epigastricpain": "Upper abdominal pain",
        "emesis": "Vomiting",
        "nausea": "Nausea",
        "diarrhea": "Diarrhea",
        "constipation": "Constipation",
        "gibleeding": "Gastrointestinal bleeding",
        "giproblem": "Gastrointestinal problem",
        "rectalpain": "Rectal pain",
        "rectalbleeding": "Rectal bleeding",
        "swallowedforeignbody": "Swallowed foreign body",
    },
    "Genitourinary and reproductive": {
        "flankpain": "Flank pain",
        "dysuria": "Painful urination",
        "hematuria": "Blood in urine",
        "urinarytractinfection": "Urinary tract infection",
        "urinaryretention": "Unable to pass urine",
        "urinaryfrequency": "Frequent urination",
        "maleguproblem": "Male genitourinary problem",
        "femaleguproblem": "Female genitourinary problem",
        "testiclepain": "Testicle pain",
        "vaginalbleeding": "Vaginal bleeding",
        "vaginaldischarge": "Vaginal discharge",
        "vaginalpain": "Vaginal pain",
        "pelvicpain": "Pelvic pain",
        "abdominalpainpregnant": "Abdominal pain in pregnancy",
        "breastpain": "Breast pain",
        "groinpain": "Groin pain",
        "stdcheck": "STD check",
        "exposuretostd": "Exposure to STD",
    },
    "Trauma and injury": {
        "fall": "Fall",
        "fall>65": "Fall, age over 65",
        "multiplefalls": "Multiple falls",
        "motorvehiclecrash": "Motor vehicle crash",
        "motorcyclecrash": "Motorcycle crash",
        "fulltrauma": "Major trauma (full trauma alert)",
        "modifiedtrauma": "Trauma (modified trauma alert)",
        "trauma": "Trauma",
        "assaultvictim": "Assault",
        "headinjury": "Head injury",
        "facialinjury": "Facial injury",
        "eyeinjury": "Eye injury",
        "shoulderinjury": "Shoulder injury",
        "arminjury": "Arm injury",
        "wristinjury": "Wrist injury",
        "handinjury": "Hand injury",
        "fingerinjury": "Finger injury",
        "thumbinjury": "Thumb injury",
        "ribinjury": "Rib injury",
        "leginjury": "Leg injury",
        "kneeinjury": "Knee injury",
        "ankleinjury": "Ankle injury",
        "footinjury": "Foot injury",
        "toeinjury": "Toe injury",
        "laceration": "Cut (laceration)",
        "headlaceration": "Cut to the head",
        "faciallaceration": "Cut to the face",
        "extremitylaceration": "Cut to an arm or leg",
        "burn": "Burn",
        "animalbite": "Animal bite",
        "insectbite": "Insect bite",
        "bodyfluidexposure": "Body fluid exposure",
    },
    "Musculoskeletal pain": {
        "backpain": "Back pain",
        "neckpain": "Neck pain",
        "shoulderpain": "Shoulder pain",
        "armpain": "Arm pain",
        "elbowpain": "Elbow pain",
        "wristpain": "Wrist pain",
        "handpain": "Hand pain",
        "fingerpain": "Finger pain",
        "ribpain": "Rib pain",
        "hippain": "Hip pain",
        "legpain": "Leg pain",
        "kneepain": "Knee pain",
        "anklepain": "Ankle pain",
        "footpain": "Foot pain",
        "toepain": "Toe pain",
        "jawpain": "Jaw pain",
        "jointswelling": "Joint swelling",
        "armswelling": "Arm swelling",
        "fingerswelling": "Finger swelling",
        "footswelling": "Foot swelling",
        "generalizedbodyaches": "Body aches",
    },
    "Mental health and substance use": {
        "suicidal": "Suicidal thoughts",
        "homicidal": "Homicidal thoughts",
        "psychiatricevaluation": "Psychiatric evaluation",
        "anxiety": "Anxiety",
        "depression": "Depression",
        "panicattack": "Panic attack",
        "hallucinations": "Hallucinations",
        "psychoticsymptoms": "Psychotic symptoms",
        "agitation": "Agitation",
        "alcoholintoxication": "Alcohol intoxication",
        "alcoholproblem": "Alcohol problem",
        "withdrawal-alcohol": "Alcohol withdrawal",
        "drugproblem": "Drug problem",
        "drug/alcoholassessment": "Drug or alcohol assessment",
        "detoxevaluation": "Detox evaluation",
        "addictionproblem": "Addiction problem",
        "overdose-accidental": "Accidental overdose",
        "overdose-intentional": "Intentional overdose",
        "poisoning": "Poisoning",
        "ingestion": "Ingestion of a harmful substance",
    },
    "Skin and wounds": {
        "rash": "Rash",
        "allergicreaction": "Allergic reaction",
        "abscess": "Abscess",
        "cellulitis": "Cellulitis",
        "follow-upcellulitis": "Cellulitis, follow-up",
        "woundcheck": "Wound check",
        "woundinfection": "Wound infection",
        "woundre-evaluation": "Wound re-evaluation",
        "suture/stapleremoval": "Stitch or staple removal",
        "skinproblem": "Skin problem",
        "skinirritation": "Skin irritation",
        "cyst": "Cyst",
        "mass": "Lump (mass)",
        "tickremoval": "Tick removal",
        "bleeding/bruising": "Bleeding or bruising",
        "facialswelling": "Facial swelling",
        "oralswelling": "Mouth swelling",
    },
    "Eye, ear, nose, throat and dental": {
        "sorethroat": "Sore throat",
        "earpain": "Ear pain",
        "otalgia": "Earache (otalgia)",
        "earproblem": "Ear problem",
        "dentalpain": "Dental pain",
        "facialpain": "Facial pain",
        "epistaxis": "Nosebleed",
        "eyeproblem": "Eye problem",
        "eyepain": "Eye pain",
        "eyeredness": "Red eye",
        "conjunctivitis": "Conjunctivitis",
        "foreignbodyineye": "Foreign body in the eye",
        "blurredvision": "Blurred vision",
    },
    "Fever and general": {
        "fever": "Fever",
        "fever-9weeksto74years": "Fever, age 9 weeks to 74 years",
        "fever-75yearsorolder": "Fever, age 75 or older",
        "feverimmunocompromised": "Fever, weakened immune system",
        "chills": "Chills",
        "fatigue": "Fatigue",
        "dehydration": "Dehydration",
        "pain": "Pain",
        "sicklecellpain": "Sickle cell pain",
        "elevatedbloodsugar-symptomatic": "High blood sugar, with symptoms",
        "elevatedbloodsugar-nosymptoms": "High blood sugar, no symptoms",
        "hyperglycemia": "High blood sugar (hyperglycemia)",
        "decreasedbloodsugar-symptomatic": "Low blood sugar, with symptoms",
        "abnormallab": "Abnormal lab result",
        "medicalproblem": "Medical problem",
        "medicalscreening": "Medical screening",
        "medicationrefill": "Medication refill",
        "medicationproblem": "Medication problem",
        "post-opproblem": "Problem after surgery",
        "other": "Other",
    },
}

RED_FLAGS = {
    "Chest pain": ["chestpain", "chesttightness"],
    "Difficulty breathing": [
        "shortnessofbreath", "breathingdifficulty", "dyspnea", "respiratorydistress", "breathingproblem",
    ],
    "New or changed headache": ["headache-newonsetornewsymptoms"],
}

LABELS = {
    complaint: label
    for complaints in COMPLAINTS_BY_SYSTEM.values()
    for complaint, label in complaints.items()
}
SYSTEMS = {
    complaint: system
    for system, complaints in COMPLAINTS_BY_SYSTEM.items()
    for complaint in complaints
}


def complaint_columns(df: pd.DataFrame) -> list[str]:
    return [column for column in df.columns if column.startswith(PREFIX)]


def strip_prefix(column: str) -> str:
    return column.removeprefix(PREFIX)


def label(column: str) -> str:
    return LABELS[strip_prefix(column)]


def system(column: str) -> str:
    return SYSTEMS[strip_prefix(column)]


def check_coverage(columns: list[str]) -> None:
    names = {strip_prefix(column) for column in columns}
    unlabelled = names - LABELS.keys()
    unused = LABELS.keys() - names
    if unlabelled or unused:
        raise ValueError(f"Unlabelled: {sorted(unlabelled)}. Not in data: {sorted(unused)}")


def has_any(df: pd.DataFrame, names: list[str]) -> pd.Series:
    return df[[PREFIX + name for name in names]].eq(1).any(axis=1)


def red_flag_masks(df: pd.DataFrame) -> dict[str, pd.Series]:
    return {flag: has_any(df, names) for flag, names in RED_FLAGS.items()}


def frequency(df: pd.DataFrame) -> pd.DataFrame:
    columns = complaint_columns(df)
    visits = df[columns].sum().astype(int)
    table = pd.DataFrame({
        "complaint": [label(column) for column in columns],
        "system": [system(column) for column in columns],
        "visits": visits.to_numpy(),
    }, index=columns)
    table["pct_of_visits"] = table["visits"] / len(df) * 100
    return table.sort_values("visits", ascending=False)


def esi_counts(df: pd.DataFrame, target: str = "esi") -> pd.DataFrame:
    return df.groupby(target)[complaint_columns(df)].sum().T.astype(int)


def esi_shares(counts: pd.DataFrame) -> pd.DataFrame:
    return counts.div(counts.sum(axis=1), axis=0) * 100


def normalized_entropy(shares: pd.DataFrame) -> pd.Series:
    probabilities = shares.to_numpy() / 100
    with np.errstate(divide="ignore", invalid="ignore"):
        terms = np.where(probabilities > 0, probabilities * np.log(probabilities), 0.0)
    return pd.Series(-terms.sum(axis=1) / np.log(shares.shape[1]), index=shares.index)


def mean_level(shares: pd.DataFrame) -> pd.Series:
    levels = shares.columns.to_numpy(dtype=float)
    return (shares * levels).sum(axis=1) / 100
