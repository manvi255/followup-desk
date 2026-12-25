"""Invented reports, invented patients and pre-written answers for the demo screen."""

REPORTS = [
    {"id": "R-01", "text": "Heart size is normal. There is a 9 mm nodule in the left lower lung. No pleural effusion. "
                           "Comparison with older films would help. If none are available, chest CT could be performed.",
     "follow_up": "yes", "evidence": "If none are available, chest CT could be performed.",
     "action": "Look for older films. If there are none, arrange a chest CT."},
    {"id": "R-02", "text": "Patchy opacity in the right lower lobe, most likely pneumonia. "
                           "Repeat chest X-ray in 6 weeks to confirm that it has cleared.",
     "follow_up": "yes", "evidence": "Repeat chest X-ray in 6 weeks to confirm that it has cleared.",
     "action": "Arrange a repeat chest X-ray in 6 weeks."},
    {"id": "R-03", "text": "No fracture is seen on this chest film. "
                           "If rib pain continues, dedicated rib views may be helpful.",
     "follow_up": "yes", "evidence": "If rib pain continues, dedicated rib views may be helpful.",
     "action": "Check whether the rib pain continues, and arrange rib views if it does."},
    {"id": "R-04", "text": "Vague density in the right upper lung. CT may be useful to look at this further.",
     "follow_up": "yes", "evidence": "CT may be useful to look at this further.", "action": "Arrange a chest CT."},
    {"id": "R-05", "text": "Small round density near the left hilum. Follow-up imaging in 3 months is suggested.",
     "follow_up": "yes", "evidence": "Follow-up imaging in 3 months is suggested.",
     "action": "Arrange follow-up imaging in 3 months."},
    {"id": "R-06", "text": "Mild opacity at the left base. A follow-up film would be reasonable after treatment.",
     "follow_up": "yes", "evidence": "Recommend a follow-up film in two weeks.", "action": "Arrange a follow-up film."},
    {"id": "R-07", "text": "Opacity at the right base, concerning for infection. Heart size is normal.",
     "follow_up": "no", "evidence": "", "action": ""},
    {"id": "R-08", "text": "The lungs are clear. No acute disease.", "follow_up": "no", "evidence": "", "action": ""},
]

PATIENTS = [
    {"patient_id": "P-201", "name": "Asha Verma", "born": "1961", "report_id": "R-01"},
    {"patient_id": "P-202", "name": "Ravi Menon", "born": "1974", "report_id": "R-02"},
    {"patient_id": "P-203", "name": "Meera Shah", "born": "1988", "report_id": "R-03"},
    {"patient_id": "P-204", "name": "Neha Rao", "born": "1979", "report_id": "R-04"},
    {"patient_id": "P-205", "name": "Neha Rao", "born": "1992", "report_id": "R-04"},
    {"patient_id": "P-206", "name": "Kabir Das", "born": "1969", "report_id": "R-06"},
    {"patient_id": "P-207", "name": "Tara Iyer", "born": "1983", "report_id": "R-07"},
    {"patient_id": "P-208", "name": "Imran Ali", "born": "1990", "report_id": "R-08"},
]
