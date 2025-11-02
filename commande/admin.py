from django.contrib import admin
from .models import Commande, ArticleCommande
# Register your models here.
admin.site.register(Commande)
admin.site.register(ArticleCommande)