from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from article.models import Article
from django.db.models import Q
from stock.models import Stock
from user.models import UserProfile
from stockmanagement.middleware import role_required  # Add this import
from commande.models import ArticleCommande
from collections import defaultdict



def disable_cache(response):
    response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    return response

@never_cache
@login_required(login_url='/loginpage/')
@role_required(['employe'])  # Use the decorator correctly
def list_articles(request):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')
    
    articles = Article.objects.all()

    # Get all ArticleCommande linked to commandes 'en_cours'
    commandes_en_cours = ArticleCommande.objects.filter(
        commande__etatCommande="en_cours"
    ).select_related('article')

    # Build a map: article.id -> commande.id (or True if you don't need commande id)
    article_commande_map = {ac.article.id: ac.commande.id for ac in commandes_en_cours}

    context = {
        'articles': articles,
        'article_commande_map': article_commande_map
    }

    response = render(request, 'listarticles.html', context)
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def get_articles(request):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')  

    articles = Article.objects.all()

    # Fetch ongoing commandes with related article and commande
    commandes_en_cours_qs = ArticleCommande.objects.select_related('commande', 'article') \
        .filter(commande__etatCommande='en_cours')

    # Map article IDs to list of commandes (to allow multiple commandes per article)
    article_commande_map = defaultdict(list)
    for ac in commandes_en_cours_qs:
        article_commande_map[ac.article.id].append(ac.commande)

    # Calculate quantities based on Stock mouvements
    mouvements = Stock.objects.select_related('article').all()
    quantites = {}

    for mvt in mouvements:
        art_id = mvt.article.id
        quantites[art_id] = quantites.get(art_id, 0)
        if mvt.type == 'entree':
            quantites[art_id] += mvt.quantiteDisponible
        elif mvt.type == 'sortie':
            quantites[art_id] -= mvt.quantiteDisponible

    # Add dynamic attributes to each article: quantite and etat
    for article in articles:
        qte = quantites.get(article.id, 0)
        article.calculated_quantite = qte
        article.etat = Article.Etat.HORS_STOCK if qte <= 0 else Article.Etat.EN_STOCK
        print(f"DEBUG - Article {article.id}: qty={article.calculated_quantite}, etat={article.etat}")

    return render(request, 'articles.html', {
        'articles': articles,
        'article_commande_map': article_commande_map,
    })



@never_cache
@login_required(login_url='/loginpage/')
def create_article(request):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')
    if request.method == 'POST':
        nom = request.POST.get('nom')
        quantite = request.POST.get('quantite')
        references = request.POST.get('references')
        categorie = request.POST.get('categorie')
        prix = request.POST.get('prix')
        description = request.POST.get('description')

        if not nom or quantite is None:
            messages.error(request, "Nom et Quantité sont requis.")
            response = render(request, 'articles.html')
            return disable_cache(response)

        try:
            quantite = int(quantite)
        except ValueError:
            messages.error(request, "Quantité doit être un entier.")
            response = render(request, 'articles.html')
            return disable_cache(response)

        try:
            prix = float(prix) if prix else None
        except ValueError:
            messages.error(request, "Prix invalide.")
            response = render(request, 'articles.html')
            return disable_cache(response)

        etat = 'en_stock' if quantite > 0 else 'hors_stock'

        Article.objects.create(
            nom=nom,
            quantite=quantite,
            references=references,
            categorie=categorie,
            prix=prix,
            description=description,
            etat=etat
        )

        messages.success(request, "Article ajouté avec succès.")
        return redirect('get_articles')

    response = render(request, 'articles.html')
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def update_article(request, article_id):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')
    article = get_object_or_404(Article, pk=article_id)

    if request.method == 'POST':
        nom = request.POST.get('nom')
        quantite = request.POST.get('quantite')
        print("=== QUANTITE REÇUE ===", quantite)
        references = request.POST.get('references')
        categorie = request.POST.get('categorie')
        prix = request.POST.get('prix')
        description = request.POST.get('description')

        if not nom or quantite is None or quantite.strip() == '':
            return HttpResponse("Champs requis manquants", status=400)


        try:
            quantite = int(quantite)
        except ValueError:
            return HttpResponse("Quantité invalide", status=400)

        try:
            prix = float(prix) if prix else None
        except ValueError:
            return HttpResponse("Prix invalide", status=400)

        article.nom = nom
        article.quantite = quantite
        print("=== QUANTITE PARSÉE ===", quantite)

        article.references = references
        article.categorie = categorie
        article.prix = prix
        article.description = description
        article.etat = 'en_stock' if quantite > 0 else 'hors_stock'

        article.save()
        print("=== ARTICLE MIS À JOUR ===", article.quantite)

        return redirect('get_articles')

    response = render(request, 'article_form.html', {'article': article})
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def delete_article(request, article_id):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')
    article = get_object_or_404(Article, pk=article_id)

    if request.method == 'POST':
        article.delete()
        messages.success(request, "Article supprimé avec succès.")
        return redirect('get_articles')

    response = render(request, 'article_confirm_delete.html', {'article': article})
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def search_articles(request):
    query = request.GET.get('query', '').strip()
    articles = Article.objects.none()

    if query:
        articles = Article.objects.filter(
            Q(nom__icontains=query) | Q(references__icontains=query)
        )

    response = render(request, 'searcharticle.html', {'articles': articles, 'query': query})
    return disable_cache(response)