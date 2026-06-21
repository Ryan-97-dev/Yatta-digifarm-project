from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import Product
from .forms import ProductForm

def product_list(request):
    query = request.GET.get('q', '')
    category = request.GET.get('category', '')
    
    products = Product.objects.filter(is_available=True, approval_status__in=['approved', 'pending'])
    if query:
        products = products.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category:
        products = products.filter(category=category)
        
    context = {
        'products': products,
        'query': query,
        'category': category,
        'categories': Product.CATEGORY_CHOICES
    }
    return render(request, 'products/product_list.html', context)

def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk, is_available=True, approval_status__in=['approved', 'pending'])
    return render(request, 'products/product_detail.html', {'product': product})

@login_required
def add_product(request):
    if request.user.role != 'farmer' and not (request.user.is_superuser or request.user.role == 'admin'):
        messages.error(request, "Only farmers and admins can add products.")
        return redirect('product_list')
        
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.farmer = request.user
            product.save()
            messages.success(request, "Product added successfully!")
            return redirect('dashboard')
    else:
        form = ProductForm()
    return render(request, 'products/product_form.html', {'form': form, 'title': 'Add Product'})

@login_required
def edit_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if not (product.farmer == request.user or request.user.is_superuser or request.user.role == 'admin'):
        messages.error(request, "You do not have permission to edit this product.")
        return redirect('product_list')
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, "Product updated successfully!")
            return redirect('dashboard')
    else:
        form = ProductForm(instance=product)
    return render(request, 'products/product_form.html', {'form': form, 'title': 'Edit Product'})

@login_required
def delete_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if not (product.farmer == request.user or request.user.is_superuser or request.user.role == 'admin'):
        messages.error(request, "You do not have permission to delete this product.")
        return redirect('product_list')
    if request.method == 'POST':
        product.delete()
        messages.success(request, "Product deleted successfully!")
        return redirect('dashboard')
    return render(request, 'products/product_confirm_delete.html', {'product': product})
