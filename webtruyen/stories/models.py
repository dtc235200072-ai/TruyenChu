from django.db import models
from django.utils.text import slugify

class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True, blank=True, null=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class Story(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(unique=True, blank=True) # Để blank=True để tự động tạo
    description = models.TextField(blank=True)
    cover = models.ImageField(upload_to='covers/', blank=True, null=True)
    categories = models.ManyToManyField(Category, blank=True)
    author = models.CharField(max_length=100, blank=True, default="Đang cập nhật")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

class Chapter(models.Model):
    views = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    story = models.ForeignKey(
        Story,
        on_delete=models.CASCADE,
        related_name="chapters"
    )
    number = models.PositiveIntegerField("Số chương")
    title = models.CharField("Tiêu đề", max_length=255)
    content = models.TextField("Nội dung")

    class Meta:
        ordering = ["number"]
        unique_together = ("story", "number")

    def __str__(self):
        return f"Chương {self.number}: {self.title}"

class Audio(models.Model):
    # Dùng related_name để dễ dàng truy xuất từ Chapter
    chapter = models.OneToOneField(Chapter, on_delete=models.CASCADE, related_name="audio")
    file = models.FileField(upload_to='audio/', blank=True, null=True)

    def __str__(self):
        return f"Audio - {self.chapter.title}"