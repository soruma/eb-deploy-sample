from django.db import models

class Task(models.Model):
    STATUS_CHOICES = [
        ('NOT_STARTED', '未着手'),
        ('IN_PROGRESS', '処理中'),
        ('COMPLETED', '完了'),
    ]
    
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='NOT_STARTED'
    )
    deadline = models.DateField(blank=True, null=True)
    category = models.CharField(max_length=100, blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title
