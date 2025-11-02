from django.shortcuts import render
from django.db.models import Sum
from commande.models import Commande, ArticleCommande
from article.models import Article
from stock.models import Stock
from fournisseur.models import FournisseurArticle
from datetime import timedelta
from django.utils import timezone
from datetime import datetime, timedelta, date
import json

from datetime import date, timedelta
from django.db.models import Sum, F, Min, Max, Avg
from django.db.models.functions import TruncMonth
from django.shortcuts import render
from django.core.serializers.json import DjangoJSONEncoder

from datetime import date, timedelta
from django.db.models.functions import TruncDay, TruncWeek, TruncMonth, TruncYear
from django.db.models import Sum, F, Min, Max, Avg
from django.core.serializers.json import DjangoJSONEncoder
import json

# Create your views here.

def gethistorique_view(request):
    today = date.today()
    first_day_of_this_month = today.replace(day=1)
    first_day_of_last_month = (first_day_of_this_month - timedelta(days=1)).replace(day=1)

    # Basic metrics
    total_revenue = Commande.objects.filter(etatCommande='complete').aggregate(Sum('prix'))['prix__sum'] or 0
    total_orders = Commande.objects.count()
    average_order_value = total_revenue / total_orders if total_orders else 0
    total_stock_qty = Article.objects.aggregate(Sum('quantite'))['quantite__sum'] or 0

    current_month_revenue = Commande.objects.filter(
        dateCommande__gte=first_day_of_this_month,
        etatCommande='complete'
    ).aggregate(Sum('prix'))['prix__sum'] or 0

    last_month_revenue = Commande.objects.filter(
        dateCommande__gte=first_day_of_last_month,
        dateCommande__lt=first_day_of_this_month,
        etatCommande='complete'
    ).aggregate(Sum('prix'))['prix__sum'] or 0

    sales_growth = ((current_month_revenue - last_month_revenue) / last_month_revenue * 100) if last_month_revenue else 0

    # Helper to get revenue aggregation per timeline
    def get_revenue_aggregated(timeline):
        trunc_map = {
            'day': TruncDay,
            'week': TruncWeek,
            'month': TruncMonth,
            'year': TruncYear,
        }
        trunc_func = trunc_map.get(timeline, TruncMonth)
        qs = (
            Commande.objects.filter(etatCommande='complete')
            .annotate(period=trunc_func('dateCommande'))
            .values('period')
            .annotate(total=Sum('prix'))
            .order_by('period')
        )
        data = [{"date": r["period"].strftime("%Y-%m-%d") if timeline in ['day', 'week'] else r["period"].strftime("%Y-%m"), "revenue": r["total"]} for r in qs]
        labels = [item["date"] for item in data]
        values = [item["revenue"] for item in data]
        return labels, values

    # Prepare revenue data sets for all timelines
    revenue_data_sets = {}
    for tl in ['day', 'week', 'month', 'year']:
        labels, values = get_revenue_aggregated(tl)
        revenue_data_sets[tl] = {'labels': labels, 'values': values}

    # Similarly for stock movements (entries and exits)
    def get_stock_aggregated(timeline, type_):
        trunc_map = {
            'day': TruncDay,
            'week': TruncWeek,
            'month': TruncMonth,
            'year': TruncYear,
        }
        trunc_func = trunc_map.get(timeline, TruncMonth)
        qs = (
            Stock.objects.filter(type=type_)
            .annotate(period=trunc_func('date'))
            .values('period')
            .annotate(movement=Sum('quantiteDisponible'))
            .order_by('period')
        )
        data = [{"date": r["period"].strftime("%Y-%m-%d") if timeline in ['day', 'week'] else r["period"].strftime("%Y-%m"), "movement": r["movement"] or 0} for r in qs]
        return data

    stock_data_sets = {}
    for tl in ['day', 'week', 'month', 'year']:
        entries_data = get_stock_aggregated(tl, 'entree')
        exits_data = get_stock_aggregated(tl, 'sortie')

        # Combine dates
        dates = sorted(set([d['date'] for d in entries_data] + [d['date'] for d in exits_data]))

        entries_values = [next((e['movement'] for e in entries_data if e['date'] == date), 0) for date in dates]
        exits_values = [next((e['movement'] for e in exits_data if e['date'] == date), 0) for date in dates]

        stock_data_sets[tl] = {
            'labels': dates,
            'entries': entries_values,
            'exits': exits_values
        }

    # Other data unchanged
    article_qs = (
        ArticleCommande.objects.values('article__nom')
        .annotate(demand=Sum('quantite'))
        .order_by('-demand')[:10]
    )
    articles_data = [{"nom": a["article__nom"], "demand": a["demand"]} for a in article_qs]
    growth_potential_data = [{"article": a["article__nom"], "growth": a["demand"] * 0.1} for a in article_qs]

    total_purchase_cost = FournisseurArticle.objects.aggregate(total=Sum('prix_achat'))['total'] or 0
    profit = total_revenue - total_purchase_cost

    low_stock_articles = Article.objects.filter(quantite__lt=10)
    low_stock_value = low_stock_articles.aggregate(
        total=Sum(F('quantite') * F('prix'))
    )['total'] or 0

    sales_per_article = ArticleCommande.objects.values('article__nom').annotate(
        total_sales=Sum(F('quantite') * F('prix_unitaire'))
    ).order_by('-total_sales')

    supplier_spend = Commande.objects.values('fournisseur__nom').annotate(
        total_spend=Sum('prix')
    ).order_by('-total_spend')

    cost_per_article = FournisseurArticle.objects.values('article__nom').annotate(
        min_cost=Min('prix_achat'),
        max_cost=Max('prix_achat'),
        avg_cost=Avg('prix_achat')
    ).order_by('article__nom')

    context = {
        'total_revenue': total_revenue,
        'total_orders': total_orders,
        'average_order_value': round(average_order_value, 2),
        'total_stock_qty': total_stock_qty,
        'sales_growth': round(sales_growth, 2),

        # Pass full data sets as JSON for dynamic charts
        'revenue_data_sets': json.dumps(revenue_data_sets, cls=DjangoJSONEncoder),
        'stock_data_sets': json.dumps(stock_data_sets, cls=DjangoJSONEncoder),

        'articles_data': articles_data,
        'growth_potential_data': growth_potential_data,
        'total_purchase_cost': total_purchase_cost,
        'profit': round(profit, 2),
        'low_stock_value': low_stock_value,
        'sales_per_article': sales_per_article,
        'supplier_spend': supplier_spend,
        'cost_per_article': cost_per_article,
    }

    return render(request, 'historique.html', context)