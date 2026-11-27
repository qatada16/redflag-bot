# --- IITT TRIAGE CRITERIA ---
IITT_CRITERIA = {
    "adult": {
        "age_range": "≥12 years",
        "high_risk_vitals": {
            "HR": {"low": 60, "high": 130},
            "RR": {"low": 10, "high": 30},
            "Temp": {"low": 36, "high": 39},
            "SpO2": {"threshold": 92},
            "AVPU": "other than A (Alert)"
        },
        "red_criteria": {
            "immediate_resuscitation": [
                {
                    "category": "General",
                    "criteria": ["Unresponsive"],
                    "action": "MOVE TO HIGH ACUITY RESUSCITATION AREA IMMEDIATELY",
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Airway & Breathing",
                    "criteria": [
                        "Stridor",
                        "Respiratory distress",
                        "Central cyanosis"
                    ],
                    "details": {
                        "respiratory_distress_adult": [
                            "Very fast or very slow breathing",
                            "Inability to talk or walk unaided",
                            "Accessory muscle use (neck, intercostal, abdominal)",
                            "Confused, sleepy or agitated"
                        ]
                    },
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Circulation",
                    "criteria": [
                        "Capillary refill >3 sec",
                        "Weak and fast pulse",
                        "Heavy bleeding",
                        "HR <50 or >150"
                    ],
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Other",
                    "criteria": [
                        "High-risk trauma",
                        "Poisoning/ingestion or dangerous chemical exposure",
                        "Threatened limb",
                        "Snake bite",
                        "Acute chest or abdominal pain (>50 years old)",
                        "ECG with acute ischaemia (if done)",
                        "Violent or aggressive"
                    ],
                    "details": {
                        "high_risk_trauma": {
                            "general": [
                                "Fall from twice person's height",
                                "Penetrating trauma excluding distal to knee/elbow with bleeding controlled",
                                "Polytrauma (injuries in multiple body areas)",
                                "Patient with bleeding disorder or on anticoagulation",
                                "Pregnant",
                                "Crush injury"
                            ],
                            "road_traffic": [
                                "High speed motor vehicle crash",
                                "Pedestrian or cyclist hit by vehicle",
                                "Motor vehicle crash without a seatbelt",
                                "Trapped or thrown from vehicle (including motorcycle)",
                                "Other person in same vehicle died at scene"
                            ]
                        },
                        "threatened_limb": [
                            "Pulseless limb OR",
                            "Painful limb with one of: pale, weak, numb, or massive swelling after trauma"
                        ],
                        "major_burns": [
                            "Greater than 15% body surface area (partial or full thickness)",
                            "Circumferential or involving face or neck",
                            "Inhalation injury",
                            "Any burn in age <2 or age >70"
                        ],
                        "ingestion_exposure": [
                            "High risk ingestion or exposure requiring time-dependent intervention"
                        ]
                    },
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Pregnant",
                    "criteria": [
                        "Heavy bleeding",
                        "Severe abdominal pain",
                        "Seizures or altered mental status",
                        "Severe headache",
                        "Visual changes",
                        "SBP ≥160 or DBP ≥110",
                        "Active labour",
                        "Trauma"
                    ],
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Disability",
                    "criteria": [
                        "Active convulsions",
                        "Any two of: Altered mental status, Stiff neck, Hypothermia or fever, Headache",
                        "Hypoglycaemia"
                    ],
                    "severity": "LIFE-THREATENING"
                }
            ]
        },
        "yellow_criteria": {
            "clinical_treatment_area": [
                {
                    "category": "Airway & Breathing",
                    "criteria": [
                        "Any swelling/mass of mouth, throat or neck",
                        "Wheezing (no red criteria)"
                    ],
                    "severity": "URGENT"
                },
                {
                    "category": "Circulation",
                    "criteria": [
                        "Vomits everything or ongoing diarrhoea",
                        "Unable to feed or drink",
                        "Severe pallor (no red criteria)",
                        "Ongoing bleeding (no red criteria)",
                        "Recent fainting"
                    ],
                    "severity": "URGENT"
                },
                {
                    "category": "Other",
                    "criteria": [
                        "New rash worsening over hours or peeling (no red criteria)",
                        "Visible acute limb deformity",
                        "Open fracture",
                        "Suspected dislocation",
                        "Other trauma/burns (no red criteria)",
                        "Known diagnosis requiring urgent surgical intervention",
                        "Sexual assault",
                        "Acute testicular/scrotal pain or priapism",
                        "Unable to pass urine",
                        "Exposure requiring time-sensitive prophylaxis (eg. animal bite, needlestick)",
                        "Pregnancy, referred for complications"
                    ],
                    "severity": "URGENT"
                },
                {
                    "category": "Disability",
                    "criteria": [
                        "Altered mental status or agitation (no red criteria)",
                        "Acute general weakness",
                        "Acute focal neurologic complaint",
                        "Acute visual disturbance",
                        "Severe pain (no red criteria)"
                    ],
                    "severity": "URGENT"
                }
            ]
        }
    },
    "pediatric": {
        "age_range": "<12 years",
        "high_risk_vitals": {
            "Temp": {"low": 36, "high": 39},
            "SpO2": {"threshold": 92},
            "AVPU": "other than A (Alert)",
            "RR": {
                "<1_year": {"low": 25, "high": 50},
                "1-4_years": {"low": 20, "high": 40},
                "5-12_years": {"low": 10, "high": 30}
            },
            "HR": {
                "<1_year": {"low": 90, "high": 180},
                "1-4_years": {"low": 80, "high": 160},
                "5-12_years": {"low": 70, "high": 140}
            }
        },
        "red_criteria": {
            "immediate_resuscitation": [
                {
                    "category": "General",
                    "criteria": ["Unresponsive"],
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Airway & Breathing",
                    "criteria": [
                        "Stridor",
                        "Respiratory distress",
                        "Central cyanosis"
                    ],
                    "details": {
                        "respiratory_distress_child": [
                            "Very fast breathing",
                            "Inability to talk, eat or breastfeed",
                            "Nasal flaring, grunting",
                            "Accessory muscle use (e.g., head nodding, chest indrawing)"
                        ]
                    },
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Circulation",
                    "criteria": [
                        "Capillary refill >3 sec",
                        "Weak and fast pulse",
                        "Heavy bleeding",
                        "Cold extremities",
                        "Any two of: Lethargy, Sunken eyes, Very slow skin pinch, Drinks poorly"
                    ],
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Other",
                    "criteria": [
                        "Any infant <8 days old",
                        "Age <2 months and temp <36 or >39°C",
                        "High-risk trauma",
                        "Threatened limb",
                        "Acute testicular/scrotal pain or priapism",
                        "Snake bite",
                        "Poisoning/ingestion or dangerous chemical exposure",
                        "Pregnant with adult red criteria"
                    ],
                    "severity": "LIFE-THREATENING"
                },
                {
                    "category": "Disability",
                    "criteria": [
                        "Active convulsions",
                        "Altered mental status (confused, restless, continuously irritable or lethargic) with stiff neck, hypothermia or fever",
                        "Hypoglycaemia (if known)"
                    ],
                    "severity": "LIFE-THREATENING"
                }
            ]
        },
        "yellow_criteria": {
            "clinical_treatment_area": [
                {
                    "category": "Airway & Breathing",
                    "criteria": [
                        "Any swelling/mass of mouth, throat or neck",
                        "Wheezing (no red criteria)"
                    ],
                    "severity": "URGENT"
                },
                {
                    "category": "Circulation",
                    "criteria": [
                        "Unable to feed or drink",
                        "Vomits everything",
                        "Ongoing diarrhoea",
                        "Dehydration",
                        "Severe pallor (no red criteria)"
                    ],
                    "severity": "URGENT"
                },
                {
                    "category": "Other",
                    "criteria": [
                        "Any infant 8 days to 6 months old",
                        "Malnutrition with visible severe wasting OR oedema of both feet",
                        "Trauma/burn (no red criteria)",
                        "Sexual assault",
                        "Known diagnosis requiring urgent surgical intervention",
                        "New rash worsening over hours or peeling (no red criteria)",
                        "Exposure requiring time-sensitive prophylaxis (e.g. animal bite)",
                        "Pregnancy (no red criteria)",
                        "Headache (no red criteria)"
                    ],
                    "severity": "URGENT"
                },
                {
                    "category": "Disability",
                    "criteria": [
                        "Restless, continuously irritable or lethargy",
                        "Severe pain"
                    ],
                    "severity": "URGENT"
                }
            ]
        }
    }
}

# --- RED FLAG DISEASE DATABASE ---

RED_FLAG_CONDITIONS = {
    "cardiovascular": [
        {
            "id": "mi_acute",
            "name": "Acute Myocardial Infarction (MI)",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ DOOR-TO-BALLOON TIME: <90 minutes",
            "classic_triad": ["Chest pain", "Radiation to arm/jaw/back", "Diaphoresis (sweating)"],
            "symptoms": {
                "primary": ["chest pain", "chest pressure", "chest tightness", "crushing sensation"],
                "associated": ["left arm pain", "jaw pain", "back pain", "shoulder pain", 
                             "diaphoresis", "sweating", "nausea", "vomiting", 
                             "shortness of breath", "dyspnea", "anxiety", "sense of doom"],
                "radiation": ["radiating pain", "pain spreading", "arm numbness"]
            },
            "risk_factors": ["age >50", "male", "smoking", "hypertension", "diabetes", 
                           "family history", "hyperlipidemia"],
            "physical_exam": ["diaphoresis", "pale", "tachycardia", "hypotension", "S4 gallop"],
            "investigations": [
                "ECG (STAT) - Look for ST elevation, Q waves, T wave inversions",
                "Troponin I/T (serial every 3-6 hours)",
                "CK-MB",
                "Chest X-ray",
                "Echocardiography"
            ],
            "immediate_management": [
                "Immediate cardiac monitoring and IV access",
                "Administer oxygen if hypoxic",
                "Obtain STAT ECG and initiate reperfusion protocol",
                "Activate catheterization lab for PCI",
                "Consider thrombolysis if PCI unavailable",
                "Prepare for potential complications (arrhythmias, cardiogenic shock)"
            ],
            "differential": ["Aortic dissection", "Pulmonary embolism", "Pneumothorax", 
                           "Pericarditis", "GERD", "Costochondritis"],
            "red_flag_score": 10,
            "mortality": "High - 5-10% in-hospital mortality",
            "iitt_mapping": ["Acute chest pain (>50 years old)", "ECG with acute ischaemia"]
        },
        {
            "id": "aortic_dissection",
            "name": "Aortic Dissection",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ SURGICAL EMERGENCY - Minutes count",
            "classic_triad": ["Sudden severe chest pain", "Tearing/ripping quality", "Radiation to back"],
            "symptoms": {
                "primary": ["sudden severe chest pain", "tearing pain", "ripping sensation", "worst pain ever"],
                "associated": ["back pain", "abdominal pain", "syncope", "altered consciousness",
                             "neurological deficits", "limb weakness", "pulse deficit"],
                "radiation": ["interscapular pain", "migrating pain"]
            },
            "risk_factors": ["hypertension", "marfan syndrome", "ehlers-danlos", "bicuspid aortic valve",
                           "cocaine use", "pregnancy", "trauma"],
            "physical_exam": ["blood pressure differential >20mmHg between arms", "pulse deficit",
                            "aortic regurgitation murmur", "hypotension", "neurological deficits"],
            "investigations": [
                "CT Angiography (GOLD STANDARD)",
                "Chest X-ray - widened mediastinum",
                "Transesophageal Echo (TEE)",
                "D-dimer (if low, helps rule out)"
            ],
            "immediate_management": [
                "IMMEDIATE vascular surgery consultation",
                "Aggressive blood pressure control to reduce shear stress",
                "Monitor in intensive care setting",
                "Prepare for emergency surgical intervention for Type A dissections",
                "Assess for end-organ perfusion complications"
            ],
            "differential": ["MI", "Pulmonary embolism", "Pericarditis", "Esophageal rupture"],
            "red_flag_score": 10,
            "mortality": "Type A: 1-2% per hour if untreated",
            "iitt_mapping": ["Acute chest pain (>50 years old)", "Weak and fast pulse"]
        },
        {
            "id": "pulmonary_embolism",
            "name": "Pulmonary Embolism (PE)",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ ANTICOAGULATION URGENT",
            "classic_triad": ["Difficulty breathing", "Pleuritic chest pain", "Leg swelling (DVT)"],
            "symptoms": {
                "primary": ["dyspnea", "shortness of breath", "difficulty breathing", "tachypnea"],
                "associated": ["pleuritic chest pain", "cough", "hemoptysis", "syncope",
                             "leg swelling", "calf pain", "leg redness"],
                "sudden_onset": ["sudden dyspnea", "sudden chest pain"]
            },
            "risk_factors": ["recent surgery", "immobilization", "long flight", "DVT history",
                           "malignancy", "pregnancy", "oral contraceptives", "obesity", "smoking"],
            "physical_exam": ["tachypnea", "tachycardia", "hypoxia", "unilateral leg swelling",
                            "positive Homan sign", "DVT signs"],
            "investigations": [
                "Wells Score/PERC rule",
                "D-dimer (sensitive, not specific)",
                "CT Pulmonary Angiography (CTPA) - GOLD STANDARD",
                "V/Q scan (if CT contraindicated)",
                "Lower extremity Doppler ultrasound",
                "ABG - hypoxemia, hypocapnia",
                "ECG - S1Q3T3 pattern, sinus tachycardia",
                "Troponin, BNP (prognostic)"
            ],
            "immediate_management": [
                "High-flow oxygen and respiratory support",
                "Immediate anticoagulation initiation for high suspicion cases",
                "Assess for thrombolysis candidacy in massive PE with hemodynamic instability",
                "Consider IVC filter if anticoagulation contraindicated",
                "Monitor for right heart strain and hemodynamic compromise"
            ],
            "differential": ["Pneumonia", "Pneumothorax", "MI", "Pericarditis", "Anxiety"],
            "red_flag_score": 9,
            "mortality": "Massive PE: 25-30% without treatment",
            "iitt_mapping": ["Respiratory distress", "Central cyanosis", "SpO2 <92%"]
        }
    ],
    
    "neurological": [
        {
            "id": "subarachnoid_hemorrhage",
            "name": "Subarachnoid Hemorrhage (SAH)",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ NEUROSURGICAL EMERGENCY",
            "classic_triad": ["Sudden severe headache", "Neck stiffness", "Photophobia"],
            "symptoms": {
                "primary": ["thunderclap headache", "sudden severe headache", "worst headache of life",
                          "headache reaching maximum intensity in seconds"],
                "associated": ["neck stiffness", "nuchal rigidity", "photophobia", "phonophobia",
                             "nausea", "vomiting", "loss of consciousness", "confusion",
                             "seizure", "focal neurological deficits"],
                "sentinel": ["sentinel headache days before"]
            },
            "risk_factors": ["smoking", "hypertension", "family history", "PCKD", 
                           "connective tissue disorders", "AVM", "aneurysm"],
            "physical_exam": ["nuchal rigidity", "Kernig sign", "Brudzinski sign",
                            "subhyaloid hemorrhages on fundoscopy", "cranial nerve palsies",
                            "altered consciousness"],
            "investigations": [
                "Non-contrast CT head (STAT) - 95% sensitive in first 24hrs",
                "Lumbar puncture if CT negative - xanthochromia, RBCs",
                "CT Angiography - identify aneurysm",
                "Digital Subtraction Angiography (DSA) - GOLD STANDARD"
            ],
            "immediate_management": [
                "IMMEDIATE neurosurgery consultation",
                "ICU admission for continuous monitoring",
                "Aggressive blood pressure control to prevent rebleeding",
                "Initiate seizure prophylaxis",
                "Prepare for aneurysm securing procedure (coiling or clipping)",
                "Monitor for complications: rebleeding, vasospasm, hydrocephalus"
            ],
            "differential": ["Meningitis", "Migraine", "Tension headache", "Cervical dissection"],
            "red_flag_score": 10,
            "mortality": "30-40% mortality, 30% severe disability",
            "iitt_mapping": ["Altered mental status with stiff neck and headache", "Active convulsions"]
        },
        {
            "id": "stroke_acute",
            "name": "Acute Ischemic Stroke",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ tPA WINDOW: 4.5 hours | THROMBECTOMY: 24 hours",
            "classic_triad": ["Sudden weakness", "Facial droop", "Speech difficulty"],
            "symptoms": {
                "primary": ["unilateral weakness", "facial droop", "arm drift", "leg weakness",
                          "dysarthria", "slurred speech", "aphasia"],
                "associated": ["confusion", "vision loss", "diplopia", "ataxia", "vertigo",
                             "severe headache", "altered consciousness"],
                "fast_criteria": ["Face drooping", "Arm weakness", "Speech difficulty", "Time critical"]
            },
            "risk_factors": ["hypertension", "diabetes", "atrial fibrillation", "smoking",
                           "hyperlipidemia", "age", "previous stroke/TIA"],
            "physical_exam": ["unilateral weakness", "facial droop", "dysarthria", "aphasia",
                            "visual field defects", "ataxia", "sensory deficits",
                            "NIHSS score"],
            "investigations": [
                "Non-contrast CT head (STAT) - Rule out hemorrhage",
                "CT/MR Angiography - Large vessel occlusion",
                "MRI brain with DWI - Most sensitive",
                "ECG - Atrial fibrillation",
                "Blood glucose - Rule out hypoglycemia mimics",
                "Coagulation studies if on anticoagulants"
            ],
            "immediate_management": [
                "IMMEDIATE stroke team activation",
                "Document EXACT time of symptom onset",
                "Obtain STAT non-contrast CT head",
                "Prepare for IV thrombolysis if within window and no contraindications",
                "Assess for mechanical thrombectomy candidacy",
                "Monitor for hemorrhagic transformation and cerebral edema"
            ],
            "differential": ["Hemorrhagic stroke", "Hypoglycemia", "Seizure with Todd's paralysis",
                           "Complicated migraine", "Brain tumor"],
            "red_flag_score": 10,
            "mortality": "10-20% mortality, high disability rate",
            "iitt_mapping": ["Acute focal neurologic complaint", "Altered mental status"]
        },
        {
            "id": "meningitis_bacterial",
            "name": "Bacterial Meningitis",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ ANTIBIOTICS WITHIN 1 HOUR",
            "classic_triad": ["Fever", "Neck stiffness", "Altered mental status"],
            "symptoms": {
                "primary": ["severe headache", "high fever", "neck stiffness", "altered mental status"],
                "associated": ["photophobia", "phonophobia", "nausea", "vomiting",
                             "seizures", "rash", "petechiae", "confusion", "lethargy"],
                "pediatric": ["irritability", "poor feeding", "bulging fontanelle"]
            },
            "risk_factors": ["immunocompromised", "splenectomy", "cochlear implant",
                           "CSF leak", "recent neurosurgery", "close contacts"],
            "physical_exam": ["nuchal rigidity", "Kernig sign positive", "Brudzinski sign positive",
                            "petechial rash (meningococcal)", "altered consciousness",
                            "cranial nerve palsies"],
            "investigations": [
                "Blood cultures BEFORE antibiotics",
                "Lumbar puncture - URGENT (unless contraindications)",
                "CSF: WBC >1000, neutrophils, low glucose, high protein, gram stain",
                "CSF culture and sensitivity",
                "CT head before LP if: focal deficit, papilledema, immunocompromised, seizure",
                "PCR for specific pathogens"
            ],
            "immediate_management": [
                "DO NOT DELAY antibiotics for imaging/LP",
                "Administer empiric antibiotics within 1 hour of recognition",
                "Initiate droplet isolation precautions",
                "Consider dexamethasone administration with or before first antibiotic dose",
                "Arrange for contact prophylaxis for close contacts"
            ],
            "differential": ["Viral meningitis", "Encephalitis", "Subarachnoid hemorrhage", "Brain abscess"],
            "red_flag_score": 10,
            "mortality": "15-30% mortality if untreated",
            "iitt_mapping": ["Any two of: Altered mental status, Stiff neck, Fever, Headache", "Active convulsions"]
        }
    ],
    
    "gastrointestinal": [
        {
            "id": "appendicitis_acute",
            "name": "Acute Appendicitis",
            "severity": "URGENT - SURGICAL",
            "time_critical": "⏰ SURGERY WITHIN 24 HOURS",
            "classic_triad": ["Periumbilical pain", "Migration to RLQ", "Fever + Anorexia"],
            "symptoms": {
                "primary": ["abdominal pain", "right lower quadrant pain", "periumbilical pain initially"],
                "associated": ["anorexia", "nausea", "vomiting", "fever", "diarrhea", "constipation"],
                "migration": ["pain migrating from periumbilical to RLQ"]
            },
            "risk_factors": ["age 10-30 years", "male", "family history"],
            "physical_exam": ["McBurney's point tenderness", "Rovsing sign", "psoas sign",
                            "obturator sign", "rebound tenderness", "guarding",
                            "low-grade fever"],
            "investigations": [
                "Alvarado score (clinical scoring)",
                "Ultrasound abdomen - first line in children/pregnant",
                "CT abdomen/pelvis with IV contrast - GOLD STANDARD in adults",
                "WBC count - leukocytosis with left shift",
                "Urinalysis - rule out UTI",
                "Pregnancy test in females",
                "CRP - elevated"
            ],
            "immediate_management": [
                "Keep patient NPO (nothing by mouth)",
                "Initiate IV fluid resuscitation",
                "Provide appropriate analgesia",
                "IMMEDIATE surgical consultation",
                "Administer preoperative antibiotics",
                "Prepare for surgical intervention (laparoscopic or open)"
            ],
            "differential": ["Ovarian torsion", "Ectopic pregnancy", "PID", "Gastroenteritis",
                           "Mesenteric adenitis", "Crohn's disease"],
            "red_flag_score": 8,
            "mortality": "<1% if operated early, 5% if perforated",
            "iitt_mapping": ["Severe abdominal pain", "Known diagnosis requiring urgent surgical intervention"]
        },
        {
            "id": "bowel_obstruction",
            "name": "Small Bowel Obstruction",
            "severity": "URGENT - SURGICAL",
            "time_critical": "⏰ SURGICAL EVALUATION URGENT",
            "classic_triad": ["Abdominal pain", "Vomiting", "Abdominal distension"],
            "symptoms": {
                "primary": ["colicky abdominal pain", "cramping pain", "nausea", "vomiting"],
                "associated": ["abdominal distension", "constipation", "no flatus",
                             "inability to pass stool", "bilious vomiting"],
                "timing": ["intermittent pain", "pain with cramping pattern"]
            },
            "risk_factors": ["previous abdominal surgery (adhesions most common)", "hernia",
                           "malignancy", "inflammatory bowel disease", "radiation"],
            "physical_exam": ["abdominal distension", "high-pitched bowel sounds early",
                            "absent bowel sounds late", "tympany on percussion",
                            "tenderness", "peritoneal signs if ischemia/perforation"],
            "investigations": [
                "Abdominal X-ray (AXR) - dilated loops, air-fluid levels",
                "CT abdomen/pelvis with IV contrast - BEST test",
                "Look for transition point, cause",
                "CBC - leukocytosis if ischemia",
                "Lactate - elevated in ischemia",
                "Electrolytes - check for derangements"
            ],
            "immediate_management": [
                "Keep patient NPO",
                "Insert nasogastric tube for decompression",
                "Aggressive IV fluid resuscitation",
                "Correct electrolyte abnormalities",
                "IMMEDIATE surgical consultation",
                "Prepare for surgical intervention if complete obstruction or signs of ischemia"
            ],
            "differential": ["Ileus", "Constipation", "Gastroenteritis", "Hernia", "Volvulus"],
            "red_flag_score": 8,
            "mortality": "2-8% if simple, up to 30% if strangulated",
            "iitt_mapping": ["Vomits everything", "Severe pain", "Known diagnosis requiring urgent surgical intervention"]
        },
        {
            "id": "gi_bleeding_upper",
            "name": "Upper GI Bleeding",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ RESUSCITATION + ENDOSCOPY URGENT",
            "classic_triad": ["Hematemesis", "Melena", "Hemodynamic instability"],
            "symptoms": {
                "primary": ["hematemesis", "coffee-ground vomiting", "melena", "black tarry stools"],
                "associated": ["dizziness", "syncope", "weakness", "confusion",
                             "abdominal pain", "dyspepsia history"],
                "severity_indicators": ["bright red blood", "large volume", "hypotension", "tachycardia"]
            },
            "risk_factors": ["NSAID use", "anticoagulation", "alcohol abuse", "liver disease",
                           "H. pylori", "peptic ulcer history", "varices"],
            "physical_exam": ["hypotension", "tachycardia", "pallor", "altered mental status",
                            "stigmata of liver disease", "melena on DRE"],
            "investigations": [
                "Glasgow-Blatchford score (risk stratification)",
                "Hemoglobin/Hematocrit - may be normal initially",
                "Type and cross-match - at least 2-4 units",
                "Coagulation studies - PT/INR, aPTT",
                "Platelet count",
                "LFTs - liver disease assessment",
                "Upper endoscopy (EGD) - therapeutic and diagnostic"
            ],
            "immediate_management": [
                "Establish two large-bore IV accesses",
                "Initiate aggressive IV fluid resuscitation",
                "Prepare for blood transfusion based on severity",
                "Correct coagulopathy if present",
                "URGENT gastroenterology consultation for endoscopy",
                "Consider ICU admission for massive bleeding or hemodynamic instability"
            ],
            "differential": ["Peptic ulcer", "Esophageal varices", "Mallory-Weiss tear",
                           "Gastritis", "Esophagitis", "Malignancy"],
            "red_flag_score": 9,
            "mortality": "5-10% overall, higher with varices",
            "iitt_mapping": ["Heavy bleeding", "Weak and fast pulse", "Capillary refill >3 sec"]
        }
    ],
    
    "respiratory": [
        {
            "id": "tension_pneumothorax",
            "name": "Tension Pneumothorax",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ NEEDLE DECOMPRESSION IMMEDIATE",
            "classic_triad": ["Sudden chest pain", "Dyspnea", "Tracheal deviation"],
            "symptoms": {
                "primary": ["sudden severe chest pain", "severe dyspnea", "respiratory distress"],
                "associated": ["anxiety", "agitation", "cyanosis", "hypotension", "cardiac arrest"],
                "onset": ["sudden onset", "after trauma", "after procedure"]
            },
            "risk_factors": ["trauma", "mechanical ventilation", "COPD", "asthma",
                           "central line placement", "tall thin males (spontaneous)"],
            "physical_exam": ["decreased breath sounds on affected side", "hyperresonance to percussion",
                            "tracheal deviation away from affected side", "jugular venous distension",
                            "hypotension", "tachycardia", "respiratory distress"],
            "investigations": [
                "CLINICAL DIAGNOSIS - Do NOT wait for imaging if suspected",
                "Chest X-ray if stable - absent lung markings, mediastinal shift",
                "CT chest - if diagnosis unclear and patient stable",
                "ABG - hypoxemia, respiratory alkalosis/acidosis"
            ],
            "immediate_management": [
                "Administer 100% oxygen",
                "IMMEDIATE needle decompression if tension pneumothorax suspected",
                "Follow with chest tube (tube thoracostomy) placement",
                "For simple pneumothorax, manage based on size and symptoms",
                "Avoid positive pressure ventilation if possible"
            ],
            "differential": ["Pulmonary embolism", "MI", "Pericardial tamponade", "Simple pneumothorax"],
            "red_flag_score": 10,
            "mortality": "Near 100% if untreated, <5% if recognized and treated",
            "iitt_mapping": ["Respiratory distress", "High-risk trauma", "Central cyanosis"]
        },
        {
            "id": "status_asthmaticus",
            "name": "Status Asthmaticus (Severe Asthma)",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ AIRWAY EMERGENCY - ICU",
            "classic_triad": ["Severe dyspnea", "Silent chest", "Altered mental status"],
            "symptoms": {
                "primary": ["severe dyspnea", "wheezing", "chest tightness", "cough"],
                "associated": ["inability to speak full sentences", "using accessory muscles",
                             "tripod positioning", "diaphoresis", "anxiety", "confusion"],
                "severe_indicators": ["silent chest", "altered consciousness", "exhaustion"]
            },
            "risk_factors": ["previous severe exacerbation", "previous intubation", "poor control",
                           "non-adherence to medications", "recent ED visits/hospitalizations"],
            "physical_exam": ["severe respiratory distress", "tachypnea >30", "tachycardia >120",
                            "accessory muscle use", "paradoxical breathing", "pulsus paradoxus >25mmHg",
                            "decreased breath sounds (silent chest ominous)", "inability to lie flat"],
            "investigations": [
                "Peak expiratory flow rate (PEFR) - <50% predicted is severe",
                "Pulse oximetry - SpO2 may be normal initially",
                "ABG - initial respiratory alkalosis, then respiratory acidosis (ominous)",
                "Chest X-ray - rule out pneumothorax, pneumonia",
                "ECG - sinus tachycardia, may show RV strain"
            ],
            "immediate_management": [
                "Administer high-flow oxygen to target SpO2 93-95%",
                "Initiate continuous nebulized bronchodilator therapy",
                "Administer systemic corticosteroids",
                "Consider ICU admission for severe cases",
                "Prepare for possible intubation if clinical deterioration occurs",
                "Avoid sedatives unless intubating"
            ],
            "differential": ["Anaphylaxis", "COPD exacerbation", "Pulmonary embolism",
                           "Foreign body aspiration", "Pneumothorax"],
            "red_flag_score": 9,
            "mortality": "1-2% with appropriate treatment",
            "iitt_mapping": ["Respiratory distress", "Wheezing", "Altered mental status", "SpO2 <92%"]
        }
    ],
    
    "infectious": [
        {
            "id": "sepsis_shock",
            "name": "Sepsis / Septic Shock",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ ANTIBIOTICS WITHIN 1 HOUR - SEPSIS BUNDLE",
            "classic_triad": ["Suspected infection", "Hypotension", "Organ dysfunction"],
            "symptoms": {
                "primary": ["fever or hypothermia", "chills", "confusion", "altered mental status"],
                "associated": ["tachycardia", "tachypnea", "hypotension", "oliguria",
                             "mottled skin", "poor perfusion", "dyspnea"],
                "source": ["cough", "dysuria", "abdominal pain", "wound infection", "IV site"]
            },
            "risk_factors": ["immunocompromised", "diabetes", "malignancy", "age extremes",
                           "recent surgery", "indwelling devices", "chronic kidney disease"],
            "physical_exam": ["fever >38.3°C or hypothermia <36°C", "tachycardia >90",
                            "hypotension SBP <90", "tachypnea >20 or PaCO2 <32",
                            "altered mental status", "mottled skin", "decreased urine output"],
            "investigations": [
                "qSOFA score ≥2 (RR≥22, AMS, SBP≤100)",
                "Lactate level - >2 mmol/L (>4 severe)",
                "Blood cultures x2 (different sites) BEFORE antibiotics",
                "CBC - leukocytosis or leukopenia",
                "Procalcitonin",
                "Source identification: UA/UCx, CXR, imaging as indicated",
                "Coagulation studies - DIC screening",
                "Metabolic panel - renal function, electrolytes"
            ],
            "immediate_management": [
                "Initiate SEPSIS HOUR-1 BUNDLE protocol",
                "Obtain blood cultures before administering antibiotics",
                "Administer broad-spectrum antibiotics within 1 hour of recognition",
                "Initiate rapid crystalloid resuscitation for hypotension or elevated lactate",
                "Initiate vasopressor support if hypotensive despite fluid resuscitation",
                "Identify and control source of infection",
                "Arrange for ICU admission"
            ],
            "differential": ["Severe infection without sepsis", "Cardiogenic shock",
                           "Hypovolemic shock", "Anaphylaxis"],
            "red_flag_score": 10,
            "mortality": "Sepsis: 15-30%, Septic shock: 40-50%",
            "iitt_mapping": ["Altered mental status with fever", "Weak and fast pulse", "Capillary refill >3 sec", "Cold extremities"]
        }
    ],
    
    "obstetric": [
        {
            "id": "ectopic_pregnancy",
            "name": "Ectopic Pregnancy (Ruptured)",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ SURGICAL EMERGENCY",
            "classic_triad": ["Abdominal pain", "Vaginal bleeding", "Positive pregnancy test"],
            "symptoms": {
                "primary": ["lower abdominal pain", "pelvic pain", "vaginal bleeding", "amenorrhea"],
                "associated": ["shoulder tip pain (referred)", "dizziness", "syncope", "weakness"],
                "rupture_signs": ["sudden severe pain", "peritoneal signs", "shock"]
            },
            "risk_factors": ["PID history", "tubal surgery", "IVF", "IUD use", "previous ectopic",
                           "smoking", "endometriosis"],
            "physical_exam": ["abdominal tenderness", "cervical motion tenderness", "adnexal mass/tenderness",
                            "peritoneal signs if ruptured", "hypotension", "tachycardia"],
            "investigations": [
                "Quantitative β-hCG",
                "Transvaginal ultrasound - empty uterus, adnexal mass, free fluid",
                "Hemoglobin - assess blood loss",
                "Type and cross-match",
                "Discriminatory zone: β-hCG >1500-2000 should see intrauterine pregnancy on TVUS"
            ],
            "immediate_management": [
                "Establish IV access with large-bore cannulas",
                "Initiate aggressive fluid resuscitation if signs of rupture or shock",
                "Type and cross-match blood",
                "URGENT OB/GYN consultation",
                "Prepare for emergency surgical intervention for ruptured or unstable cases",
                "Monitor vital signs closely"
            ],
            "differential": ["Ovarian torsion", "Appendicitis", "Miscarriage", "PID", "Ovarian cyst rupture"],
            "red_flag_score": 9,
            "mortality": "0.5% if diagnosed early, higher if ruptured with delay",
            "iitt_mapping": ["Pregnant with heavy bleeding", "Pregnant with severe abdominal pain", "Pregnant with trauma"]
        },
        {
            "id": "eclampsia",
            "name": "Eclampsia / Severe Preeclampsia",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ DELIVERY + SEIZURE CONTROL URGENT",
            "classic_triad": ["Hypertension", "Proteinuria", "Seizures (eclampsia)"],
            "symptoms": {
                "primary": ["severe hypertension", "headache", "visual changes", "seizures"],
                "associated": ["right upper quadrant pain", "nausea", "vomiting",
                             "hyperreflexia", "altered consciousness"],
                "severe_features": ["BP ≥160/110", "symptoms", "lab abnormalities"]
            },
            "risk_factors": ["nulliparity", "multiple gestation", "chronic hypertension", "diabetes",
                           "obesity", "age extremes", "previous preeclampsia"],
            "physical_exam": ["severe hypertension", "generalized edema", "hyperreflexia + clonus",
                            "altered mental status", "seizure activity"],
            "investigations": [
                "Blood pressure - SBP≥160 or DBP≥110",
                "Urinalysis - proteinuria",
                "24-hour urine protein or protein/creatinine ratio",
                "CBC - thrombocytopenia <100,000",
                "LFTs - elevated transaminases (>2x normal)",
                "Creatinine - elevated >1.1 or doubled",
                "LDH - hemolysis",
                "Peripheral smear - schistocytes"
            ],
            "immediate_management": [
                "Initiate magnesium sulfate for seizure prophylaxis and treatment",
                "Aggressively control severe hypertension",
                "Manage seizure activity",
                "Prepare for delivery as definitive treatment",
                "Monitor for magnesium toxicity and have calcium gluconate available",
                "Arrange for ICU-level care"
            ],
            "differential": ["Gestational hypertension", "Chronic hypertension", "HELLP syndrome",
                           "Epilepsy", "Cerebral venous thrombosis"],
            "red_flag_score": 10,
            "mortality": "Maternal: <1% in developed countries if treated, 10-15% untreated",
            "iitt_mapping": ["Pregnant with seizures", "Pregnant with altered mental status", "Pregnant with SBP ≥160 or DBP ≥110", "Pregnant with severe headache", "Pregnant with visual changes"]
        }
    ],

    "endocrine": [
        {
            "id": "dka",
            "name": "Diabetic Ketoacidosis (DKA)",
            "severity": "LIFE-THREATENING",
            "time_critical": "⏰ FLUIDS + INSULIN URGENT",
            "classic_triad": ["Hyperglycemia", "Ketosis", "Acidosis"],
            "symptoms": {
                "primary": ["polyuria", "polydipsia", "thirst", "fatigue", "weakness"],
                "associated": ["nausea", "vomiting", "abdominal pain", "fruity breath", 
                             "confusion", "shortness of breath", "weight loss"],
                "onset": ["gradual onset over days", "acute decompensation"]
            },
            "risk_factors": ["type 1 diabetes", "omission of insulin", "infection", "stress", "new onset diabetes"],
            "physical_exam": ["tachycardia", "hypotension", "dry mucous membranes", 
                            "Kussmaul breathing (deep rapid breathing)", "fruity breath odor",
                            "altered mental status"],
            "investigations": [
                "Blood Glucose >250 mg/dL",
                "ABG/VBG - pH <7.3, HCO3 <18",
                "Serum Ketones - positive",
                "Urinalysis - glucosuria, ketonuria",
                "Electrolytes - anion gap >10",
                "ECG - check for hyperkalemia signs"
            ],
            "immediate_management": [
                "Initiate aggressive IV fluid resuscitation",
                "Begin insulin therapy after ensuring adequate potassium levels",
                "Monitor and replace electrolytes, especially potassium",
                "Identify and treat underlying precipitating cause",
                "Arrange for ICU admission",
                "Implement frequent monitoring of glucose and electrolytes"
            ],
            "differential": ["HHS", "Alcoholic ketoacidosis", "Starvation ketosis", "Lactic acidosis"],
            "red_flag_score": 9,
            "mortality": "<1% if treated properly, higher in elderly/comorbidities",
            "iitt_mapping": ["Altered mental status", "Vomits everything", "Dehydration", "Respiratory distress"]
        }
    ]
}