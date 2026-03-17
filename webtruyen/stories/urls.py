from django.urls import path
from . import views

urlpatterns = [
    path('', views.story_list, name='story_list'),
    path('story/<int:story_id>/', views.story_detail, name='story_detail'),
    path('chapter/<int:chapter_id>/', views.chapter_detail, name='chapter_detail'),
    path('the-loai/<slug:slug>/', views.stories_by_category, name='stories_by_category'),
    path('search/', views.search_stories, name='search_stories'),
    path('search-ajax/', views.search_ajax, name='search_ajax'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('search-ajax/', views.search_ajax, name='search_ajax'),

]
