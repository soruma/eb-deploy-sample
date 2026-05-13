import json
import logging
from datetime import datetime
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render, get_object_or_404
from .models import Task

logger = logging.getLogger(__name__)


def index(request):
    """メインページ（HTML テンプレート）"""
    return render(request, 'index.html')


@csrf_exempt
@require_http_methods(["GET"])
def get_tasks(request):
    """タスク一覧取得 API"""
    tasks = Task.objects.all().values(
        'id', 'title', 'description', 'status', 'deadline',
        'category', 'completed_at', 'created_at', 'updated_at'
    )
    return JsonResponse(list(tasks), safe=False)


@csrf_exempt
@require_http_methods(["POST"])
def create_task(request):
    """タスク作成 API"""
    try:
        print(f"Request body: {request.body}")
        data = json.loads(request.body)
        print(f"Parsed data: {data}")
        
        title = data.get('title', '').strip() if data.get('title') else ''
        
        if not title:
            return JsonResponse({'error': 'title is required and cannot be empty'}, status=400)
        
        task = Task.objects.create(
            title=title,
            description=data.get('description', '').strip() if data.get('description') else '',
            status=data.get('status', 'NOT_STARTED'),
            deadline=data.get('deadline') or None,
            category=data.get('category', '').strip() if data.get('category') else ''
        )
        return JsonResponse({
            'id': task.id,
            'title': task.title,
            'description': task.description,
            'status': task.status,
            'deadline': task.deadline.isoformat() if task.deadline else None,
            'category': task.category,
            'completed_at': task.completed_at.isoformat() if task.completed_at else None,
            'created_at': task.created_at.isoformat(),
            'updated_at': task.updated_at.isoformat()
        }, status=201)
    except json.JSONDecodeError as e:
        logger.error(f'JSON decode error: {e}')
        print(f"JSON decode error: {e}")
        return JsonResponse({'error': f'Invalid JSON: {str(e)}'}, status=400)
    except Exception as e:
        logger.error(f'Create task error: {e}', exc_info=True)
        print(f"Create task error: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
@require_http_methods(["PUT"])
def update_task(request, task_id):
    """タスク更新 API"""
    try:
        data = json.loads(request.body)
        task = get_object_or_404(Task, id=task_id)
        
        if 'title' in data:
            task.title = data['title']
        if 'description' in data:
            task.description = data['description']
        if 'status' in data:
            task.status = data['status']
        if 'deadline' in data:
            task.deadline = data['deadline'] or None
        if 'category' in data:
            task.category = data['category']
        
        task.save()
        
        return JsonResponse({
            'id': task.id,
            'title': task.title,
            'description': task.description,
            'status': task.status,
            'deadline': task.deadline.isoformat() if task.deadline else None,
            'category': task.category,
            'completed_at': task.completed_at.isoformat() if task.completed_at else None,
            'created_at': task.created_at.isoformat(),
            'updated_at': task.updated_at.isoformat()
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
@require_http_methods(["PATCH"])
def update_task_status(request, task_id):
    """タスクステータス変更 API"""
    try:
        data = json.loads(request.body)
        task = get_object_or_404(Task, id=task_id)
        
        if 'status' in data:
            task.status = data['status']
            if data['status'] == 'COMPLETED':
                task.completed_at = datetime.now()
            elif task.status != 'COMPLETED':
                task.completed_at = None
        
        task.save()
        
        return JsonResponse({
            'id': task.id,
            'title': task.title,
            'status': task.status,
            'completed_at': task.completed_at.isoformat() if task.completed_at else None,
            'updated_at': task.updated_at.isoformat()
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
@require_http_methods(["DELETE"])
def delete_task(request, task_id):
    """タスク削除 API"""
    try:
        task = get_object_or_404(Task, id=task_id)
        task.delete()
        return JsonResponse({'message': 'Task deleted successfully'}, status=200)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)
