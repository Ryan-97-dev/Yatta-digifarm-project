from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Avg
from products.models import Product
from advisories.models import SpecialistProfile
from .models import Review

@login_required
def add_product_review(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    if Review.objects.filter(reviewer=request.user, product=product).exists():
        messages.warning(request, "You have already reviewed this product.")
        return redirect('product_detail', pk=product_id)

    if request.method == 'POST':
        rating = request.POST.get('rating')
        comment = request.POST.get('comment', '')
        if rating:
            Review.objects.create(
                reviewer=request.user,
                product=product,
                rating=int(rating),
                comment=comment
            )
            messages.success(request, "Review submitted successfully!")
        return redirect('product_detail', pk=product_id)

    return redirect('product_detail', pk=product_id)

@login_required
def add_specialist_review(request, specialist_id):
    specialist = get_object_or_404(SpecialistProfile, pk=specialist_id)
    if Review.objects.filter(reviewer=request.user, specialist=specialist).exists():
        messages.warning(request, "You have already reviewed this specialist.")
        return redirect('specialist_detail', pk=specialist_id)

    if request.method == 'POST':
        rating = request.POST.get('rating')
        comment = request.POST.get('comment', '')
        if rating:
            Review.objects.create(
                reviewer=request.user,
                specialist=specialist,
                rating=int(rating),
                comment=comment
            )
            messages.success(request, "Review submitted successfully!")
        return redirect('specialist_detail', pk=specialist_id)

    return redirect('specialist_detail', pk=specialist_id)
