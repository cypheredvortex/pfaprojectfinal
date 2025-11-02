# stock/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.apps import apps
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from user.models import UserProfile
from article.models import Article
from stock.models import Stock
from django.db.models import Q
from django.utils import timezone
from stockmanagement.middleware import role_required
from django.utils import timezone
from datetime import datetime

# Helper to disable caching
def disable_cache(response):
    response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    return response

@never_cache
@login_required(login_url='/loginpage/')
@role_required(['employe'])
def liststocks_view(request):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')
    response = render(request, 'liststocks.html')
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def get_stocks(request):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')

    Stock = apps.get_model('stock', 'Stock')
    Article = apps.get_model('article', 'Article')

    stocks = Stock.objects.all()
    articles = Article.objects.all()

    response = render(request, 'stocks.html', {
        'stocks': stocks,
        'articles': articles,
    })
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def get_stock_form(request):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')

    Stock = apps.get_model('stock', 'Stock')
    Article = apps.get_model('article', 'Article')

    stocks = Stock.objects.all()
    articles = Article.objects.all()

    response = render(request, 'stock_form.html', {  # <--- here 'stock_form.html'
        'stocks': stocks,
        'articles': articles,
    })
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def update_stock_view(request, stock_id):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')
    stock = get_object_or_404(Stock, pk=stock_id)
    response = render(request, 'stock_form.html', {'stock': stock})
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def list_stocks(request):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')

    Stock = apps.get_model('stock', 'Stock')

    stocks = Stock.objects.all()
    response = render(request, 'liststocks.html', {
        'stocks': stocks,
    })
    return disable_cache(response)

@never_cache
@login_required(login_url='/loginpage/')
def create_stock(request):
    if request.method == 'POST':
        article_id = request.POST.get('article')
        quantite = request.POST.get('quantiteDisponible')
        seuilAlerte = request.POST.get('seuilAlerte')
        type = request.POST.get('type')
        # etatStock = request.POST.get('etatStock')
        etatStock = 'en_alerte' if quantite < seuilAlerte else 'hors_alerte'
        date = request.POST.get('date')  # Capture the date
        try:
            article = Article.objects.get(id=article_id)
            quantite = int(quantite)
            seuilAlerte = int(seuilAlerte)
            date = timezone.datetime.strptime(date, '%Y-%m-%d').date()

            # Calculate new article quantity depending on stock type
            if type == 'entree':
                new_article_quantity = article.quantite + quantite
            elif type == 'sortie':
                new_article_quantity = article.quantite - quantite
                if new_article_quantity < 0:
                    return render(request, 'stocks.html', {
                        'stocks': Stock.objects.all(),
                        'articles': Article.objects.all(),
                        'error': 'La quantité en stock ne peut pas devenir négative.'
                    })
            else:
                return render(request, 'stocks.html', {
                    'stocks': Stock.objects.all(),
                    'articles': Article.objects.all(),
                    'error': 'Type de stock invalide.'
                })

            # Determine etatStock based on new quantity and seuilAlerte
            etatStock = 'en_alerte' if new_article_quantity < seuilAlerte else 'hors_alerte'

            # Create the Stock record
            stock = Stock.objects.create(
                article=article,
                quantiteDisponible=quantite,
                seuilAlerte=seuilAlerte,
                type=type,
                etatStock=etatStock,
                utilisateur=request.user,
                date=date
            )

            # Update the Article quantity and etat
            article.quantite = new_article_quantity
            article.etat = Article.Etat.EN_STOCK if new_article_quantity > 0 else Article.Etat.HORS_STOCK
            article.save()

            return redirect('get_stocks')

        except (ValueError, TypeError, Article.DoesNotExist) as e:
            return render(request, 'stocks.html', {
                'stocks': Stock.objects.all(),
                'articles': Article.objects.all(),
                'error': 'Erreur dans les champs du formulaire: ' + str(e)
            })


@never_cache
@login_required(login_url='/loginpage/')
def update_stock(request, stock_id):
    stock = get_object_or_404(Stock, id=stock_id)

    if request.method == 'POST':
        article_nom = request.POST.get('article')  # Using nom to fetch Article
        quantiteDisponible_new = request.POST.get('quantiteDisponible')
        seuilAlerte = request.POST.get('seuilAlerte')
        type_new = request.POST.get('type')
        date_mouvement = request.POST.get('date')

        try:
            article = Article.objects.get(nom=article_nom)
            quantiteDisponible_new = int(quantiteDisponible_new)
            seuilAlerte = int(seuilAlerte)

            # Calculate etatStock based on new quantity and seuilAlerte
            if quantiteDisponible_new == 0:
                etatStock = Stock.EtatChoices.EN_RUPTURE
            elif quantiteDisponible_new <= seuilAlerte:
                etatStock = Stock.EtatChoices.EN_ALERTE
            else:
                etatStock = Stock.EtatChoices.HORS_ALERTE

            # Calculate the difference in stock quantity depending on the type

            # Previous stock quantity and type
            quantiteDisponible_old = stock.quantiteDisponible
            type_old = stock.type
            article_old = stock.article

            # If article changed, we need to revert old quantity from old article, and apply new quantity to new article
            if article_old != article:
                # Revert old stock effect from old article
                if type_old == 'entree':
                    article_old.quantite -= quantiteDisponible_old
                else:  # sortie
                    article_old.quantite += quantiteDisponible_old
                article_old.etat = Article.Etat.EN_STOCK if article_old.quantite > 0 else Article.Etat.HORS_STOCK
                article_old.save()

                # Apply new stock effect to new article
                if type_new == 'entree':
                    new_article_quantity = article.quantite + quantiteDisponible_new
                else:
                    new_article_quantity = article.quantite - quantiteDisponible_new
                    if new_article_quantity < 0:
                        return render(request, 'stocks.html', {
                            'stocks': Stock.objects.all(),
                            'articles': Article.objects.all(),
                            'error': 'La quantité en stock ne peut pas devenir négative.'
                        })
                article.quantite = new_article_quantity
                article.etat = Article.Etat.EN_STOCK if new_article_quantity > 0 else Article.Etat.HORS_STOCK
                article.save()

            else:
                # Same article, calculate net quantity change for article
                # Remove old stock effect
                if type_old == 'entree':
                    net_quantity = article.quantite - quantiteDisponible_old
                else:
                    net_quantity = article.quantite + quantiteDisponible_old

                # Apply new stock effect
                if type_new == 'entree':
                    new_article_quantity = net_quantity + quantiteDisponible_new
                else:
                    new_article_quantity = net_quantity - quantiteDisponible_new

                if new_article_quantity < 0:
                    return render(request, 'stocks.html', {
                        'stocks': Stock.objects.all(),
                        'articles': Article.objects.all(),
                        'error': 'La quantité en stock ne peut pas devenir négative.'
                    })

                article.quantite = new_article_quantity
                article.etat = Article.Etat.EN_STOCK if new_article_quantity > 0 else Article.Etat.HORS_STOCK
                article.save()

            # Update stock record
            stock.article = article
            stock.quantiteDisponible = quantiteDisponible_new
            stock.seuilAlerte = seuilAlerte
            stock.type = type_new
            stock.etatStock = etatStock
            stock.date = timezone.datetime.strptime(date_mouvement, '%Y-%m-%d').date() if date_mouvement else stock.date
            stock.utilisateur = request.user
            stock.save()

            return redirect('get_stocks')

        except (ValueError, TypeError, Article.DoesNotExist) as e:
            return render(request, 'stocks.html', {
                'stocks': Stock.objects.all(),
                'articles': Article.objects.all(),
                'error': 'Erreur dans les champs du formulaire: ' + str(e)
            })

    return render(request, 'stock_form.html', {
        'stocks': Stock.objects.all(),
        'articles': Article.objects.all(),
        'stock': stock,
        'article': stock.article
    })

from django.shortcuts import get_object_or_404, redirect
from django.apps import apps
from django.contrib.auth.decorators import login_required
from django.db.models import Sum

@never_cache
@login_required(login_url='/loginpage/')
def delete_stock(request, stock_id):
    Stock = apps.get_model('stock', 'Stock')
    Article = apps.get_model('article', 'Article')

    stock = get_object_or_404(Stock, id=stock_id)
    article = stock.article

    if request.method == 'POST':
        # Delete the stock movement
        stock.delete()

        # Recalculate article quantity based on remaining stock movements
        total_entrees = Stock.objects.filter(article=article, type='entree')\
                            .aggregate(Sum('quantiteDisponible'))['quantiteDisponible__sum'] or 0
        total_sorties = Stock.objects.filter(article=article, type='sortie')\
                            .aggregate(Sum('quantiteDisponible'))['quantiteDisponible__sum'] or 0
        new_quantite = total_entrees - total_sorties

        # Update article quantity and status
        article.quantite = max(new_quantite, 0)
        article.etat = Article.Etat.EN_STOCK if article.quantite > 0 else Article.Etat.HORS_STOCK
        article.save()

    return redirect('get_stocks')

def search_stocks(request):
    query = request.GET.get('query', '').strip()

    stocks = Stock.objects.none()  # Default to empty queryset

    if query:
        # Search for stocks whose associated article's nom or references contain the query
        stocks = Stock.objects.filter(
            Q(article__nom__icontains=query) | Q(article__references__icontains=query)
        )

    return render(request, 'searchstock.html', {'stocks': stocks, 'query': query})


@never_cache
@login_required(login_url='/loginpage/')
def set_stock_en_alerte(request, stock_id):
    if not request.user.is_authenticated:
        return redirect('/loginpage/')
    stock = get_object_or_404(Stock, id=stock_id)
    stock.etatStock = Stock.EtatChoices.EN_ALERTE
    stock.save()
    # Redirect back to the stock list page (or wherever you want)
    return redirect('list_stocks')