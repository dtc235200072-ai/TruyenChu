from django.shortcuts import render, get_object_or_404
from .models import Story, Chapter, Audio, Category, Comment
from .models import Rating
from django.http import JsonResponse
import requests
import json
from django.utils import timezone
from datetime import timedelta
from django.db.models import Sum, Value, Max, Prefetch, Avg, Q, Count
from django.db.models.functions import Coalesce
from .models import ReadingHistory
import unicodedata
import re
import time
from django.core.files.base import ContentFile
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib import messages
from django.shortcuts import redirect
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
import os

# ─────────────────────────────────────────────
# HELPER: Lấy top truyện theo khoảng thời gian
# Nếu không đủ dữ liệu → fallback về toàn thời gian
# ─────────────────────────────────────────────
def get_top_stories(days=None, limit=10):
    """
    Lấy top truyện theo lượt xem.
    - Nếu days được truyền vào: lọc chapter trong khoảng thời gian đó.
    - Nếu không có dữ liệu đủ (< 3 truyện): fallback về toàn thời gian.
    """
    now = timezone.now()

    if days:
        qs = Story.objects.filter(
            chapters__created_at__gte=now - timedelta(days=days)
        ).annotate(
            total_views=Coalesce(Sum('chapters__views'), Value(0))
        ).order_by('-total_views').distinct()[:limit]

        result = list(qs)

        # ✅ Fallback: nếu ít hơn 3 truyện thì lấy toàn thời gian
        if len(result) < 3:
            result = list(
                Story.objects.annotate(
                    total_views=Coalesce(Sum('chapters__views'), Value(0))
                ).order_by('-total_views')[:limit]
            )
    else:
        result = list(
            Story.objects.annotate(
                total_views=Coalesce(Sum('chapters__views'), Value(0))
            ).order_by('-total_views')[:limit]
        )

    return result


# ─────────────────────────────────────────────
# HELPER: Clean text cho TTS
# ─────────────────────────────────────────────
def clean_text_for_tts(text, max_length=800):
    text = re.sub('<[^<]+?>', '', text)
    text = re.sub(r'[^\w\s.,!?-àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđĐ\s]', '', text)
    text = re.sub(r'\s+', ' ', text)
    text = text.strip()
    sentences = re.split(r'[.!?]+', text)
    result = []
    current_len = 0
    for sentence in sentences:
        sentence = sentence.strip()
        if sentence:
            test_sentence = sentence + '. '
            if current_len + len(test_sentence) <= max_length:
                result.append(sentence)
                current_len += len(test_sentence)
            else:
                break
    final_text = '. '.join(result) + '.'
    return final_text[:max_length].strip()


# ─────────────────────────────────────────────
# VIEWS
# ─────────────────────────────────────────────
def story_list(request):
    stories = Story.objects.annotate(
        total_views=Coalesce(Sum('chapters__views'), Value(0)),
        latest_chap=Max('chapters__created_at')
    ).prefetch_related(
        Prefetch(
            'chapters',
            queryset=Chapter.objects.order_by('-created_at'),
            to_attr='latest_chaps'
        )
    ).order_by('-total_views')

    categories = Category.objects.all()

    new_updates = Story.objects.annotate(
        latest_chap=Max('chapters__created_at')
    ).order_by('-latest_chap')[:10]

    return render(request, 'stories/story_list.html', {
        'stories': stories,
        'all_categories': categories,
        'top_day': get_top_stories(days=1),
        'top_week': get_top_stories(days=7),
        'top_month': get_top_stories(days=30),
        'new_updates': new_updates,
    })


def story_detail(request, story_id):
    story = get_object_or_404(Story, id=story_id)
    chapters = story.chapters.all()

    total_views = sum(ch.views for ch in chapters)
    if story.views != total_views:
        story.views = total_views
        story.save()

    avg_rating = story.ratings.aggregate(avg=Avg('score'))['avg'] or 0

    is_following = False
    if request.user.is_authenticated:
        is_following = story.followers.filter(id=request.user.id).exists()

    comments = story.comments.all().order_by('-created_at')

    return render(request, 'stories/story_detail.html', {
        'story': story,
        'chapters': chapters,
        'avg_rating': round(avg_rating, 1),
        'is_following': is_following,
        'comments': comments,
        'top_day': get_top_stories(days=1),
        'top_week': get_top_stories(days=7),
        'top_month': get_top_stories(days=30),
    })


def chapter_detail(request, chapter_id):
    chapter = get_object_or_404(Chapter, id=chapter_id)
    chapter.views += 1
    chapter.save()

    if request.user.is_authenticated:
        ReadingHistory.objects.update_or_create(
            user=request.user,
            story=chapter.story,
            defaults={'chapter': chapter}
        )

    audio = Audio.objects.filter(chapter=chapter).order_by('-id').first()

    prev_chapter = Chapter.objects.filter(
        story=chapter.story,
        number__lt=chapter.number
    ).order_by('-number').first()

    next_chapter = Chapter.objects.filter(
        story=chapter.story,
        number__gt=chapter.number
    ).order_by('number').first()

    suggested_stories = Story.objects.exclude(
        id=chapter.story.id
    ).order_by('-views')[:6]

    return render(request, 'stories/chapter_detail.html', {
        'chapter': chapter,
        'story': chapter.story,
        'audio_url': audio.file.url if audio and audio.file and os.path.exists(audio.file.path) else None,
        'prev_chapter': prev_chapter,
        'next_chapter': next_chapter,
        'suggested_stories': suggested_stories,
    })


def search_stories(request):
    query = request.GET.get('q', '').strip()
    stories = []
    total = 0

    if query:
        stories = Story.objects.filter(
            Q(title__icontains=query) |
            Q(author__icontains=query) |
            Q(categories__name__icontains=query)
        ).annotate(chapter_count=Count('chapters')).distinct()
        total = stories.count()

    top_stories = Story.objects.order_by('-views')[:9]

    return render(request, 'stories/search_results.html', {
        'query': query,
        'stories': stories,
        'total': total,
        'top_stories': top_stories,
    })


def followed_stories(request):
    stories = []
    if request.user.is_authenticated:
        stories = request.user.followed_stories.all()

    return render(request, 'stories/followed.html', {
        'followed_stories': stories,
        'top_day': get_top_stories(days=1),
        'top_week': get_top_stories(days=7),
        'top_month': get_top_stories(days=30),
    })


def reading_history(request):
    histories = []
    if request.user.is_authenticated:
        histories = ReadingHistory.objects.filter(
            user=request.user
        ).select_related('story', 'chapter').order_by('-last_read')

    return render(request, 'stories/history.html', {
        'histories': histories,
        'top_day': get_top_stories(days=1),
        'top_week': get_top_stories(days=7),
        'top_month': get_top_stories(days=30),
    })


def category_view(request, slug):
    category = get_object_or_404(Category, slug=slug)

    stories = Story.objects.filter(categories=category).annotate(
        total_views_sum=Coalesce(Sum('chapters__views'), Value(0)),
        chapter_count=Count('chapters')
    ).prefetch_related('chapters')

    top_stories = Story.objects.annotate(
        total_views_sum=Coalesce(Sum('chapters__views'), Value(0))
    ).order_by('-total_views_sum')[:10]

    return render(request, 'stories/category.html', {
        'category': category,
        'stories': stories,
        'top_stories': top_stories,
    })


# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────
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


def logout_view(request):
    if request.method == "POST":
        logout(request)
        messages.success(request, "Bạn đã đăng xuất thành công!")
    return redirect("story_list")


# ─────────────────────────────────────────────
# AJAX
# ─────────────────────────────────────────────
def search_ajax(request):
    query = request.GET.get('q', '')
    data = []
    if query:
        stories = Story.objects.filter(title__icontains=query)[:5]
        for story in stories:
            data.append({'id': story.id, 'title': story.title})
    return JsonResponse(data, safe=False)


def add_comment(request, story_id):
    if request.method == "POST":
        content = request.POST.get('content')
        if content:
            Comment.objects.create(
                user=request.user,
                story_id=story_id,
                content=content
            )
    return redirect('story_detail', story_id=story_id)


def rate_story(request, story_id):
    if request.method == "POST":
        score = int(request.POST.get('score'))
        rating, created = Rating.objects.update_or_create(
            user=request.user,
            story_id=story_id,
            defaults={'score': score}
        )
        avg = Rating.objects.filter(story_id=story_id).aggregate(avg=Avg('score'))['avg']
        return JsonResponse({'success': True, 'avg': round(avg, 1)})


def follow_story(request, story_id):
    story = get_object_or_404(Story, id=story_id)
    if request.user in story.followers.all():
        story.followers.remove(request.user)
    else:
        story.followers.add(request.user)
    return redirect('story_detail', story_id=story.id)

def split_text_for_tts(text, max_length=800):
    """Chia text thành nhiều đoạn, mỗi đoạn <= max_length, cắt theo câu"""
    text = re.sub('<[^<]+?>', '', text)
    text = re.sub(r'\s+', ' ', text).strip()

    sentences = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    current = ""

    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= max_length:
            current += (" " if current else "") + sentence
        else:
            if current:
                chunks.append(current.strip())
            # Nếu 1 câu dài hơn max_length thì cắt thô
            if len(sentence) > max_length:
                for i in range(0, len(sentence), max_length):
                    chunks.append(sentence[i:i+max_length])
            else:
                current = sentence

    if current:
        chunks.append(current.strip())

    return chunks


@csrf_exempt
def tts_fpt(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            chapter_id = data.get("chapter_id")
            voice = data.get("voice", "banmai")
            chapter = Chapter.objects.get(id=chapter_id)

            # ✅ Kiểm tra cache: nếu đã có đủ audio thì trả về luôn
            audios = Audio.objects.filter(chapter=chapter, voice=voice).order_by('id')
            if audios.exists() and all(os.path.exists(a.file.path) for a in audios):
                urls = [a.file.url for a in audios]
                return JsonResponse({"cached": True, "urls": urls})

            # ✅ Chia nội dung thành nhiều đoạn
            chunks = split_text_for_tts(chapter.content)
            if not chunks:
                return JsonResponse({"error": "Nội dung quá ngắn"}, status=400)

            # Xóa audio cũ
            Audio.objects.filter(chapter=chapter, voice=voice).delete()

            urls = []
            for i, chunk in enumerate(chunks):
                url_fpt = "https://api.fpt.ai/hmi/tts/v5"
                headers_fpt = {
                    "api-key": "WsbyM4FYuUM0Xu4Y4U5w0DjdCscKsFlt",
                    "voice": voice,
                    "speed": "",
                    "format": "mp3"
                }
                response = requests.post(url_fpt, data=chunk.encode('utf-8'), headers=headers_fpt)

                if response.status_code != 200:
                    return JsonResponse({"error": f"FPT lỗi đoạn {i}: {response.status_code}"}, status=500)

                res_json = response.json()
                audio_link = res_json.get("async")
                if not audio_link:
                    return JsonResponse({"error": f"Không nhận được link đoạn {i}"}, status=500)

                # Chờ FPT xử lý
                audio_data = None
                for _ in range(10):
                    time.sleep(2)
                    audio_response = requests.get(audio_link)
                    if audio_response.status_code == 200 and len(audio_response.content) > 1000:
                        audio_data = audio_response.content
                        break

                if not audio_data:
                    return JsonResponse({"error": f"FPT xử lý quá lâu đoạn {i}"}, status=500)

                file_name = f"chapter_{chapter.id}_{voice}_{i}_{int(time.time())}.mp3"
                audio_obj = Audio.objects.create(chapter=chapter, voice=voice)
                audio_obj.file.save(file_name, ContentFile(audio_data), save=True)
                urls.append(audio_obj.file.url)

            return JsonResponse({"cached": False, "urls": urls})

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

@csrf_exempt
def clear_audio_cache(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            chapter_id = data.get("chapter_id")
            voice = data.get("voice")
            chapter = Chapter.objects.get(id=chapter_id)
            Audio.objects.filter(chapter=chapter, voice=voice).delete()
            return JsonResponse({"success": True})
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


# ─────────────────────────────────────────────
# UTILS
# ─────────────────────────────────────────────
def normalize_text(text):
    text = unicodedata.normalize('NFD', text)
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return text.lower()