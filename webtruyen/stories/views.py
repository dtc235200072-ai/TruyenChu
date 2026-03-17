from django.shortcuts import render, get_object_or_404
from .models import Story, Chapter, Audio, Category



def story_list(request):
    stories = Story.objects.all()
    return render(request, 'stories/story_list.html', {
        'stories': stories
    })


def story_detail(request, story_id):
    story = get_object_or_404(Story, id=story_id)

    chapters = story.chapters.all()

    return render(request, 'stories/story_detail.html', {
        'story': story,
        'chapters': chapters
    })
from django.shortcuts import render, get_object_or_404
from gtts import gTTS
from django.core.files import File
import os


def chapter_detail(request, chapter_id):
    chapter = get_object_or_404(Chapter, id=chapter_id)

    # audio (có hoặc không)
    audio = Audio.objects.filter(chapter=chapter).first()

    # chap trước
    prev_chapter = Chapter.objects.filter(
        story=chapter.story,
        id__lt=chapter.id
    ).order_by('-id').first()

    # chap sau
    next_chapter = Chapter.objects.filter(
        story=chapter.story,
        id__gt=chapter.id
    ).order_by('id').first()

    return render(request, 'stories/read_chapter.html', {
        'chapter': chapter,
        'audio_url': audio.file.url if audio else None,
        'prev_chapter': prev_chapter,
        'next_chapter': next_chapter,
    })
def stories_by_category(request, slug):
    category = get_object_or_404(Category, slug=slug)
    stories = Story.objects.filter(categories=category)

    return render(request, 'stories/story_list.html', {
        'stories': stories,
        'category': category
    })
from django.db.models import Q

def search_stories(request):
    query = request.GET.get('q')
    results = []
    if query:
        # Tìm kiếm theo tên truyện hoặc tác giả
        results = Story.objects.filter(
            Q(title__icontains=query) | Q(author__icontains=query)
        )
    return render(request, 'stories/story_list.html', {
        'stories': results,
        'search_query': query
    })
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib import messages

# View Đăng ký
def register_view(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Đăng ký thành công!")
            return redirect("story_list") # Thay bằng tên URL trang chủ của bạn
    else:
        form = UserCreationForm()
    return render(request, "stories/register.html", {"form": form})

# View Đăng nhập
def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                return redirect("story_list")
    else:
        form = AuthenticationForm()
    return render(request, "stories/login.html", {"form": form})

from django.contrib.auth import logout
from django.shortcuts import redirect
from django.contrib import messages

def logout_view(request):
    if request.method == "POST":
        logout(request)
        messages.success(request, "Bạn đã đăng xuất thành công!")
    return redirect("story_list")