let allTasks = [];
let currentFilter = 'all';

// ページ読み込み時にタスク一覧を取得
document.addEventListener('DOMContentLoaded', function() {
    loadTasks();
    setupEventListeners();
});

// イベントリスナー設定
function setupEventListeners() {
    // フォーム送信
    document.getElementById('taskForm').addEventListener('submit', handleCreateTask);
    
    // フィルターボタン
    document.querySelectorAll('.filter-btn').forEach(btn => {
        btn.addEventListener('click', handleFilterChange);
    });
}

// タスク一覧を読み込み
async function loadTasks() {
    try {
        const response = await fetch('/api/tasks/');
        const tasks = await response.json();
        allTasks = tasks;
        renderTasks();
    } catch (error) {
        console.error('タスク読み込みエラー:', error);
    }
}

// タスクを表示
function renderTasks() {
    const tasksList = document.getElementById('tasksList');
    
    let filteredTasks = allTasks;
    if (currentFilter !== 'all') {
        filteredTasks = allTasks.filter(task => task.status === currentFilter);
    }
    
    if (filteredTasks.length === 0) {
        tasksList.innerHTML = '<div class="empty-state"><div class="empty-state-icon">📭</div><p>タスクがありません</p></div>';
        return;
    }
    
    tasksList.innerHTML = filteredTasks.map(task => createTaskCard(task)).join('');
    
    // イベントリスナーをタスクボタンに設定
    document.querySelectorAll('.btn-status').forEach(btn => {
        btn.addEventListener('change', handleStatusChange);
    });
    
    document.querySelectorAll('.btn-delete').forEach(btn => {
        btn.addEventListener('click', handleDeleteTask);
    });
}

// タスクカード HTML を作成
function createTaskCard(task) {
    const statusDisplay = {
        'NOT_STARTED': '未着手',
        'IN_PROGRESS': '処理中',
        'COMPLETED': '完了'
    };
    
    const statusClass = task.status.toLowerCase().replace('_', '-');
    const statusLabel = statusDisplay[task.status] || task.status;
    
    const cardClass = `task-card ${task.status === 'COMPLETED' ? 'completed' : ''} ${task.status === 'IN_PROGRESS' ? 'in-progress' : ''}`;
    
    let metaHtml = '';
    if (task.category) {
        metaHtml += `<div class="meta-item"><span class="task-category">${escapeHtml(task.category)}</span></div>`;
    }
    if (task.deadline) {
        metaHtml += `<div class="meta-item"><strong>期限:</strong> ${formatDate(task.deadline)}</div>`;
    }
    if (task.completed_at) {
        metaHtml += `<div class="meta-item"><strong>完了:</strong> ${formatDateTime(task.completed_at)}</div>`;
    }
    
    let descriptionHtml = '';
    if (task.description) {
        descriptionHtml = `<div class="task-description">${escapeHtml(task.description)}</div>`;
    }
    
    const statusOptions = Object.entries(statusDisplay).map(([value, label]) => 
        `<option value="${value}" ${task.status === value ? 'selected' : ''}>${label}</option>`
    ).join('');
    
    return `
        <div class="${cardClass}" data-task-id="${task.id}">
            <div class="task-header">
                <div class="task-title">${escapeHtml(task.title)}</div>
                <span class="task-status status-${statusClass}">${statusLabel}</span>
            </div>
            <div class="task-content">
                ${descriptionHtml}
                <div class="task-meta">
                    ${metaHtml}
                </div>
            </div>
            <div class="task-actions">
                <select class="btn-status" data-task-id="${task.id}">
                    ${statusOptions}
                </select>
                <button class="btn-action btn-delete" data-task-id="${task.id}">削除</button>
            </div>
        </div>
    `;
}

// タスク作成ハンドラ
async function handleCreateTask(event) {
    event.preventDefault();
    
    const title = document.getElementById('title').value.trim();
    const description = document.getElementById('description').value.trim();
    const category = document.getElementById('category').value.trim();
    const deadline = document.getElementById('deadline').value;
    
    if (!title) {
        alert('タイトルを入力してください');
        return;
    }
    
    const payload = {
        title,
        description: description || null,
        category: category || null,
        deadline: deadline || null
    };
    
    console.log('Creating task with payload:', payload);
    
    try {
        const response = await fetch('/api/tasks/create/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(payload)
        });
        
        console.log('Create task response status:', response.status);
        const responseData = await response.json();
        console.log('Create task response data:', responseData);
        
        if (response.ok) {
            document.getElementById('taskForm').reset();
            loadTasks();
        } else {
            alert(`タスク作成に失敗しました: ${responseData.error}`);
        }
    } catch (error) {
        console.error('タスク作成エラー:', error);
        alert('エラーが発生しました: ' + error.message);
    }
}

// ステータス変更ハンドラ
async function handleStatusChange(event) {
    const taskId = event.target.dataset.taskId;
    const newStatus = event.target.value;
    
    try {
        const response = await fetch(`/api/tasks/${taskId}/status/`, {
            method: 'PATCH',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ status: newStatus })
        });
        
        if (response.ok) {
            loadTasks();
        } else {
            alert('ステータス更新に失敗しました');
        }
    } catch (error) {
        console.error('ステータス更新エラー:', error);
        alert('エラーが発生しました');
    }
}

// タスク削除ハンドラ
async function handleDeleteTask(event) {
    const taskId = event.target.dataset.taskId;
    const task = allTasks.find(t => t.id == taskId);
    
    if (!confirm(`「${task.title}」を削除しますか？`)) {
        return;
    }
    
    try {
        const response = await fetch(`/api/tasks/${taskId}/delete/`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            loadTasks();
        } else {
            alert('タスク削除に失敗しました');
        }
    } catch (error) {
        console.error('タスク削除エラー:', error);
        alert('エラーが発生しました');
    }
}

// フィルター変更ハンドラ
function handleFilterChange(event) {
    currentFilter = event.target.dataset.filter;
    
    // ボタンのアクティブ状態を更新
    document.querySelectorAll('.filter-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    renderTasks();
}

// ユーティリティ関数

// HTML エスケープ
function escapeHtml(text) {
    if (text === null || text === undefined) {
        return '';
    }
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return String(text).replace(/[&<>"']/g, m => map[m]);
}

// 日付フォーマット
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('ja-JP');
}

// 日時フォーマット
function formatDateTime(dateTimeString) {
    const date = new Date(dateTimeString);
    return date.toLocaleDateString('ja-JP') + ' ' + date.toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' });
}
