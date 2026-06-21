from .utils import cart_item_count


def buyer_nav_context(request):
    if request.user.is_authenticated and request.user.role == 'buyer':
        return {
            'buyer_cart_count': cart_item_count(request),
        }
    return {'buyer_cart_count': 0}
