from django.shortcuts import render, redirect,get_object_or_404
from django.http import JsonResponse
from commande.models import Commande,ArticleCommande
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from stockmanagement.middleware import role_required  
from fournisseur.models import Fournisseur
from django.utils import timezone
from article.models import Article
from django.contrib import messages
from user.models import UserProfile


# Helper to disable cache
def disable_cache(response):
    response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    return response

@never_cache
@login_required(login_url='/loginpage/')# Use the decorator correctly
def get_commands(request):
    commands = Commande.objects.all()
    response = render(request, 'listcommands.html', {'commands': commands})
    return disable_cache(response)

def order_article(request, article_id):
    if request.method == "POST":
        article = get_object_or_404(Article, id=article_id)

        # You could select the supplier dynamically — here we assume the first one exists
        fournisseur = Fournisseur.objects.first()  # Replace with logic if needed

        commande = Commande.objects.create(
            fournisseur=fournisseur,
            dateCommande=timezone.now().date(),
            etatCommande='en_cours',
            prix=article.prix  # optional: single article's price
        )

        ArticleCommande.objects.create(
            commande=commande,
            article=article,
            quantite=1,  # Default quantity; customize as needed
            prix_unitaire=article.prix
        )

        messages.success(request, "Article commandé avec succès.")
        user = UserProfile.objects.get(user=request.user)
        print("DEBUG — User:", user)
        print("DEBUG — Role:", getattr(user, 'role', 'No role attribute'))

        # Safe check for role
        if hasattr(user, 'role') and user.role == 'employe':
            return redirect('list_articles')
        else:
            return redirect('get_articles') # replace with actual URL name
        
        # return redirect('get_articles')  # Redirect to your article list or anywhere appropriate

    return redirect('get_articles')

def cancel_commande(request, article_id):
    # Find the ArticleCommande entry for this article that has a commande "en_cours"
    article_commande = ArticleCommande.objects.filter(
        article_id=article_id,
        commande__etatCommande="en_cours"
    ).select_related('commande').first()

    if not article_commande:
        messages.error(request, "Aucune commande en cours trouvée pour cet article.")
        # Redirect based on user role even on error
        user = UserProfile.objects.get(user=request.user)
        print("DEBUG — User:", user)
        print("DEBUG — Role:", getattr(user, 'role', 'No role attribute'))

        if hasattr(user, 'role') and user.role == 'employe':
            return redirect('list_articles')
        else:
            return redirect('get_articles')

    commande = article_commande.commande

    if commande.etatCommande == "annule":
        messages.info(request, "Cette commande est déjà annulée.")
    elif commande.etatCommande == "complete":
        messages.warning(request, "Impossible d'annuler une commande complétée.")
    else:
        commande.etatCommande = "annule"
        commande.save()
        messages.success(request, f"La commande #{commande.id} a été annulée avec succès.")

    # Redirect based on user role after processing
    user = UserProfile.objects.get(user=request.user)
    print("DEBUG — User:", user)
    print("DEBUG — Role:", getattr(user, 'role', 'No role attribute'))

    if hasattr(user, 'role') and user.role == 'employe':
        return redirect('list_articles')
    else:
        return redirect('get_articles')
