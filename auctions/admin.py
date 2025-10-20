from django.contrib import admin
from .models import Category, Listing, Bid, Comment


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ('title', 'creator', 'current_price', 'category', 'is_active', 'created_at')
    list_display_links = ('title',)
    list_filter = ('is_active', 'category', 'created_at')
    search_fields = ('title', 'description', 'creator__username')
    readonly_fields = ('created_at',)
    actions = ['delete_selected']

    class BidInline(admin.TabularInline):
        model = Bid
        extra = 0
        fields = ('bidder', 'amount', 'timestamp')
        readonly_fields = ('timestamp',)

    class CommentInline(admin.TabularInline):
        model = Comment
        extra = 0
        fields = ('commenter', 'text', 'timestamp')
        readonly_fields = ('timestamp',)

    inlines = [BidInline, CommentInline]


@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    list_display = ('listing', 'bidder', 'amount', 'timestamp')
    list_filter = ('timestamp',)
    search_fields = ('listing__title', 'bidder__username')
    actions = ['delete_selected']


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('listing', 'commenter', 'timestamp')
    list_filter = ('timestamp',)
    search_fields = ('listing__title', 'commenter__username', 'text')
    actions = ['delete_selected']
