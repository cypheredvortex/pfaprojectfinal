import random
from datetime import date, timedelta

from django.contrib.auth.models import User
from stock.models import Stock
from rapport.models import Rapport

vente_options = ["100", "150", "200", "250", "300", "350"]
approvisionnement_options = ["50", "100", "150", "200", "250"]
type_rapport_choices = ["journalier", "hebdomadaire", "mensuel"]

contenu_examples = [
    "Ventes stables, approvisionnement régulier.",
    "Hausse des ventes due à une promotion.",
    "Baisse des ventes en raison d'un stock limité.",
    "Approvisionnement exceptionnel cette semaine.",
    "Activité normale, pas de fluctuations majeures.",
    "Prévision de hausse des ventes le mois prochain."
]

def random_date_this_year():
    start = date(date.today().year, 1, 1)
    end = date(date.today().year, 12, 31)
    delta = end - start
    return start + timedelta(days=random.randint(0, delta.days))

stocks = list(Stock.objects.all())
users = list(User.objects.all())

if not stocks or not users:
    print("Ensure there are Stock entries and Users before running this script.")
else:
    for _ in range(20):
        Rapport.objects.create(
            stock=random.choice(stocks),
            dateRapport=random_date_this_year(),
            vente=random.choice(vente_options),
            approvisionnement=random.choice(approvisionnement_options),
            type_rapport=random.choice(type_rapport_choices),
            contenu=random.choice(contenu_examples),
            genere_par=random.choice(users)  # Use `genere_par` only if you rename field
        )

    print("✅ Successfully created 60 Rapport entries.")
