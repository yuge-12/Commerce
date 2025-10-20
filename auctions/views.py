from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import render, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.db.models import Max

from .models import User, Listing, Bid, Comment, Category
from .forms import ListingForm, BidForm, CommentForm


def index(request):
    """Display all active listings"""
    active_listings = Listing.objects.filter(is_active=True).order_by('-created_at')
    return render(request, "auctions/index.html", {
        "listings": active_listings
    })


def login_view(request):
    if request.method == "POST":
        # Attempt to sign user in
        username = request.POST["username"]
        password = request.POST["password"]
        user = authenticate(request, username=username, password=password)

        # Check if authentication successful
        if user is not None:
            login(request, user)
            return HttpResponseRedirect(reverse("index"))
        else:
            return render(request, "auctions/login.html", {
                "message": "Invalid username and/or password."
            })
    else:
        return render(request, "auctions/login.html")


def logout_view(request):
    logout(request)
    return HttpResponseRedirect(reverse("index"))


def register(request):
    if request.method == "POST":
        username = request.POST["username"]
        email = request.POST["email"]

        # Ensure password matches confirmation
        password = request.POST["password"]
        confirmation = request.POST["confirmation"]
        if password != confirmation:
            return render(request, "auctions/register.html", {
                "message": "Passwords must match."
            })

        # Attempt to create new user
        try:
            user = User.objects.create_user(username, email, password)
            user.save()
        except IntegrityError:
            return render(request, "auctions/register.html", {
                "message": "Username already taken."
            })
        login(request, user)
        return HttpResponseRedirect(reverse("index"))
    else:
        return render(request, "auctions/register.html")


@login_required
def create_listing(request):
    """Create a new auction listing"""
    if request.method == "POST":
        form = ListingForm(request.POST)
        if form.is_valid():
            listing = form.save(commit=False)
            listing.creator = request.user
            listing.current_price = listing.starting_bid
            listing.save()
            messages.success(request, "Listing created successfully!")
            return HttpResponseRedirect(reverse("index"))
    else:
        form = ListingForm()
    
    return render(request, "auctions/index.html", {
        "form": form,
        "create_mode": True
    })


def listing_detail(request, listing_id):
    """Display listing details with bidding, watchlist, and comment functionality"""
    listing = get_object_or_404(Listing, pk=listing_id)
    comments = listing.comments.all().order_by('-timestamp')
    
    # Check if user is watching this listing
    is_watching = False
    if request.user.is_authenticated:
        is_watching = listing.watchers.filter(id=request.user.id).exists()
    
    # Get the highest bid
    highest_bid = listing.bids.aggregate(Max('amount'))['amount__max']
    highest_bidder = None
    if highest_bid:
        highest_bid_obj = listing.bids.filter(amount=highest_bid).first()
        highest_bidder = highest_bid_obj.bidder if highest_bid_obj else None
    
    context = {
        "listing": listing,
        "comments": comments,
        "is_watching": is_watching,
        "highest_bidder": highest_bidder,
        "bid_form": BidForm(),
        "comment_form": CommentForm(),
        "detail_mode": True
    }
    
    # Check if current user won the auction
    if request.user.is_authenticated and not listing.is_active and listing.winner == request.user:
        context["won_auction"] = True
    
    return render(request, "auctions/index.html", context)


@login_required
def place_bid(request, listing_id):
    """Place a bid on a listing"""
    listing = get_object_or_404(Listing, pk=listing_id)
    
    if request.method == "POST":
        form = BidForm(request.POST)
        if form.is_valid():
            bid_amount = form.cleaned_data['amount']
            
            # Validate bid amount
            if bid_amount < listing.starting_bid:
                messages.error(request, "Bid must be at least the starting bid amount.")
            else:
                # Check if bid is higher than current highest bid
                highest_bid = listing.bids.aggregate(Max('amount'))['amount__max']
                if highest_bid and bid_amount <= highest_bid:
                    messages.error(request, "Bid must be higher than the current highest bid.")
                else:
                    # Create the bid
                    bid = form.save(commit=False)
                    bid.listing = listing
                    bid.bidder = request.user
                    bid.save()
                    
                    # Update listing current price
                    listing.current_price = bid_amount
                    listing.save()
                    
                    messages.success(request, "Bid placed successfully!")
    
    return HttpResponseRedirect(reverse("listing", args=[listing_id]))


@login_required
def toggle_watchlist(request, listing_id):
    """Add or remove listing from user's watchlist"""
    listing = get_object_or_404(Listing, pk=listing_id)
    
    if request.user in listing.watchers.all():
        listing.watchers.remove(request.user)
        messages.info(request, "Removed from watchlist.")
    else:
        listing.watchers.add(request.user)
        messages.info(request, "Added to watchlist.")
    
    return HttpResponseRedirect(reverse("listing", args=[listing_id]))


@login_required
def watchlist(request):
    """Display user's watchlist"""
    user_watchlist = Listing.objects.filter(watchers=request.user, is_active=True).order_by('-created_at')
    return render(request, "auctions/index.html", {
        "listings": user_watchlist,
        "watchlist_mode": True
    })


@login_required
def close_auction(request, listing_id):
    """Close an auction (only by the creator)"""
    listing = get_object_or_404(Listing, pk=listing_id)
    
    if request.user != listing.creator:
        messages.error(request, "You can only close your own listings.")
        return HttpResponseRedirect(reverse("listing", args=[listing_id]))
    
    if not listing.is_active:
        messages.info(request, "This auction is already closed.")
        return HttpResponseRedirect(reverse("listing", args=[listing_id]))
    
    # Find the highest bidder
    highest_bid = listing.bids.aggregate(Max('amount'))['amount__max']
    if highest_bid:
        highest_bid_obj = listing.bids.filter(amount=highest_bid).first()
        if highest_bid_obj:
            listing.winner = highest_bid_obj.bidder
    
    listing.is_active = False
    listing.save()
    
    messages.success(request, "Auction closed successfully!")
    return HttpResponseRedirect(reverse("listing", args=[listing_id]))


@login_required
def add_comment(request, listing_id):
    """Add a comment to a listing"""
    listing = get_object_or_404(Listing, pk=listing_id)
    
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.listing = listing
            comment.commenter = request.user
            comment.save()
            messages.success(request, "Comment added successfully!")
    
    return HttpResponseRedirect(reverse("listing", args=[listing_id]))


def categories(request):
    """Display all categories"""
    categories_list = Category.objects.all().order_by('name')
    return render(request, "auctions/index.html", {
        "categories": categories_list,
        "categories_mode": True
    })


def category_listings(request, category_id):
    """Display all active listings in a specific category"""
    category = get_object_or_404(Category, pk=category_id)
    listings = Listing.objects.filter(category=category, is_active=True).order_by('-created_at')
    
    return render(request, "auctions/index.html", {
        "category": category,
        "listings": listings,
        "category_mode": True
    })


def closed_listings(request):
    """Display all closed listings with winners"""
    closed_listings = Listing.objects.filter(is_active=False).order_by('-created_at')
    return render(request, "auctions/index.html", {
        "listings": closed_listings,
        "closed_mode": True
    })
