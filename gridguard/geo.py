"""Reference data: the 16 Casablanca districts the synthetic customer base is spread over.

`weight` skews where SGCC's labelled fraudsters are placed, so the loss map has a
realistic geography (higher in the east). Customer counts add up to SGCC's 42 372.
"""

DISTRICTS = [
    # id, name, lon, lat, customers, fraud weight
    ("anfa", "Anfa", -7.655, 33.585, 2100, 0.5),
    ("bourgogne", "Bourgogne", -7.636, 33.597, 1700, 0.4),
    ("sidi-belyout", "Sidi Belyout", -7.614, 33.597, 2400, 0.8),
    ("maarif", "Maârif", -7.638, 33.574, 2500, 0.35),
    ("mers-sultan", "Mers Sultan", -7.603, 33.584, 2300, 0.85),
    ("al-fida", "Al Fida", -7.588, 33.572, 2900, 1.3),
    ("hay-mohammadi", "Hay Mohammadi", -7.565, 33.594, 3100, 1.6),
    ("ain-sebaa", "Aïn Sebaâ", -7.538, 33.601, 2600, 1.45),
    ("sidi-bernoussi", "Sidi Bernoussi", -7.498, 33.607, 3400, 1.85),
    ("sidi-moumen", "Sidi Moumen", -7.515, 33.574, 3700, 2.1),
    ("ben-msick", "Ben M'Sick", -7.575, 33.553, 3000, 1.55),
    ("sbata", "Sbata", -7.556, 33.541, 2600, 1.5),
    ("moulay-rachid", "Moulay Rachid", -7.528, 33.548, 2172, 1.95),
    ("ain-chock", "Aïn Chock", -7.602, 33.538, 2300, 0.95),
    ("hay-hassani", "Hay Hassani", -7.668, 33.556, 3200, 1.15),
    ("oulfa", "Oulfa", -7.697, 33.545, 2400, 1.05),
]

TARIFFS = ["Résidentiel social", "Résidentiel", "Professionnel"]

FIRST = ["Youssef", "Fatima Zahra", "Mohamed", "Khadija", "Hamza", "Salma", "Omar", "Imane", "Karim", "Nadia", "Mehdi", "Sara",
         "Rachid", "Hind", "Anas", "Meryem", "Ayoub", "Houda", "Adil", "Loubna", "Hicham", "Zineb", "Amine", "Ghita", "Said", "Asmae"]
LAST = ["El Idrissi", "Benali", "Alaoui", "Bennani", "Tazi", "Chraibi", "Berrada", "El Fassi", "Lahlou", "Ouazzani", "Kettani",
        "Benjelloun", "Zniber", "Sebti", "El Mansouri", "Haddad", "Naciri", "Bouzidi", "Lazrak", "Tahiri", "Amrani", "Lamrani"]
STREETS = ["Rue", "Rue", "Boulevard", "Avenue", "Impasse", "Derb"]
