from django.shortcuts import render, get_object_or_404
from .models import Story, Chapter, Audio, Category



def story_list(request):
    stories = Story.objects.all().prefetch_related('chapters')
    categories = Category.objects.all()

    return render(request, 'stories/story_list.html', {
        'stories': stories,
        'all_categories': categories
    })


def story_detail(request, story_id):
    story = get_object_or_404(Story, id=story_id)
    chapters = story.chapters.all()

    # 🔥 top truyện (fake theo id giảm dần)
    top_stories = Story.objects.all().order_by('-id')[:7]

    return render(request, 'stories/story_detail.html', {
        'story': story,
        'chapters': chapters,
        'top_stories': top_stories
    })
from django.shortcuts import render, get_object_or_404
from gtts import gTTS
from django.core.files import File
import os


def chapter_detail(request, chapter_id):
    chapter = get_object_or_404(Chapter, id=chapter_id)
    chapter.views += 1
    chapter.save()

    # audio (có hoặc không)
    audio = Audio.objects.filter(chapter=chapter).first()

    # chap trước
    prev_chapter = Chapter.objects.filter(
        story=chapter.story,
        number__lt=chapter.number
    ).order_by('-id').first()

    # chap sau
    next_chapter = Chapter.objects.filter(
        story=chapter.story,
        number__gt=chapter.number
    ).order_by('id').first()

    return render(request, 'stories/chapter_detail.html', {
        'chapter': chapter,
        'story': chapter.story,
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

    results = Story.objects.filter(
        Q(title__icontains=query) | Q(author__icontains=query)
    ) if query else []

    return render(request, 'stories/search_results.html', {
        'stories': results,
        'search_query': query,
        'all_categories': Category.objects.all()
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
            form.save()
            messages.success(request, "Đăng ký thành công!")
            return redirect("login")
        else:
            messages.error(request, "Đăng ký thất bại!")

    else:
        form = UserCreationForm()

    return render(request, "stories/register.html", {"form": form})

# View Đăng nhập
def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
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
from django.http import JsonResponse

def search_ajax(request):
    query = request.GET.get('q', '')
    data = []

    if query:
        stories = Story.objects.filter(title__icontains=query)[:5]
        for story in stories:
            data.append({
                'id': story.id,
                'title': story.title,
            })

    return JsonResponse(data, safe=False)