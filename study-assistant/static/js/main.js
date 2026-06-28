/* 大学生学习助手 - 交互脚本 */

document.addEventListener('DOMContentLoaded', function() {
    // 拖拽上传
    const uploadZone = document.getElementById('upload-zone');
    const fileInput = document.getElementById('file-input');
    const uploadBtn = document.getElementById('upload-btn');
    const uploadForm = document.getElementById('upload-form');

    if (uploadZone && fileInput) {
        uploadZone.addEventListener('click', () => fileInput.click());

        uploadZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadZone.classList.add('dragover');
        });
        uploadZone.addEventListener('dragleave', () => {
            uploadZone.classList.remove('dragover');
        });
        uploadZone.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadZone.classList.remove('dragover');
            if (e.dataTransfer.files.length > 0) {
                fileInput.files = e.dataTransfer.files;
                updateFileLabel();
            }
        });
        fileInput.addEventListener('change', updateFileLabel);
    }

    function updateFileLabel() {
        if (fileInput.files.length > 0) {
            const file = fileInput.files[0];
            const label = uploadZone.querySelector('.file-label') || uploadZone.querySelector('p');
            if (label) {
                label.textContent = `已选择：${file.name} (${formatSize(file.size)})`;
                label.style.color = '#4F46E5';
                label.style.fontWeight = '500';
            }
            if (uploadBtn) uploadBtn.disabled = false;
        }
    }

    // 设置弹窗（API Key + 飞书）
    const settingsBtn = document.getElementById('settings-btn');
    const settingsModal = document.getElementById('settings-modal');
    const saveAllBtn = document.getElementById('save-all-btn');
    const apiKeyInput = document.getElementById('api-key-input');
    const feishuAppId = document.getElementById('feishu-app-id');
    const feishuSecret = document.getElementById('feishu-app-secret');

    if (settingsBtn && settingsModal) {
        settingsBtn.addEventListener('click', () => {
            settingsModal.classList.add('show');
            loadFeishuStatus();
            // 尝试从 sessionStorage 读取
            if (apiKeyInput) {
                const saved = sessionStorage.getItem('deepseek_api_key') || '';
                apiKeyInput.value = saved;
            }
        });
        document.querySelectorAll('.modal-close').forEach(btn => {
            btn.addEventListener('click', () => settingsModal.classList.remove('show'));
        });
        settingsModal.addEventListener('click', (e) => {
            if (e.target === settingsModal) settingsModal.classList.remove('show');
        });
    }

    if (saveAllBtn) {
        saveAllBtn.addEventListener('click', async function() {
            let saved = false;

            // 保存 API Key
            const key = apiKeyInput?.value?.trim();
            if (key) {
                try {
                    const r = await fetch('/config/api_key', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({api_key: key})
                    });
                    const data = await r.json();
                    if (data.success) {
                        sessionStorage.setItem('deepseek_api_key', key);
                        saved = true;
                    }
                } catch(e) {}
            }

            // 保存飞书配置
            const appId = feishuAppId?.value?.trim();
            const appSecret = feishuSecret?.value?.trim();
            if (appId && appSecret) {
                try {
                    const r = await fetch('/feishu/config', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            app_id: appId,
                            app_secret: appSecret
                        })
                    });
                    const data = await r.json();
                    if (data.success) {
                        saved = true;
                        showToast('飞书配置保存成功！', 'success');
                    } else {
                        showToast('飞书配置失败: ' + data.error, 'error');
                    }
                } catch(e) {
                    showToast('飞书配置保存失败', 'error');
                }
            }

            settingsModal.classList.remove('show');

            if (saved) {
                showToast('配置已保存，正在刷新...', 'success');
                setTimeout(() => window.location.reload(), 800);
            }
        });
    }

    // AI 处理状态轮询
    const statusElement = document.getElementById('processing-status');
    const sessionId = statusElement?.dataset?.sessionId;
    if (sessionId && statusElement) {
        pollStatus(sessionId);
    }
});

function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1048576).toFixed(1) + ' MB';
}

function pollStatus(sessionId) {
    const interval = setInterval(() => {
        fetch(`/status/${sessionId}`)
            .then(r => r.json())
            .then(data => {
                updateStepsUI(data.steps);
                if (data.status === 'completed' || 
                    (data.steps?.extract === 'failed' && data.steps?.mindmap === 'pending')) {
                    clearInterval(interval);
                    if (data.status === 'completed') {
                        setTimeout(() => window.location.reload(), 500);
                    }
                }
            })
            .catch(() => {});
    }, 2000);
}

function updateStepsUI(steps) {
    if (!steps) return;
    document.querySelectorAll('.step').forEach(el => {
        const stepName = el.dataset.step;
        if (stepName && steps[stepName]) {
            el.className = `step ${steps[stepName]}`;
            const statusText = {
                'done': '✅ 完成',
                'running': '⏳ 处理中...',
                'failed': '❌ 失败',
                'pending': '⏳ 等待中'
            };
            const label = el.querySelector('.step-status');
            if (label) label.textContent = statusText[steps[stepName]] || '';
        }
    });
}

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.style.cssText = `
        position: fixed; bottom: 24px; right: 24px; padding: 12px 20px;
        border-radius: 10px; font-size: 14px; font-weight: 500;
        color: white; z-index: 300; animation: slideIn 0.3s ease;
        ${type === 'success' ? 'background: #10B981;' : ''}
        ${type === 'error' ? 'background: #EF4444;' : ''}
        ${type === 'info' ? 'background: #4F46E5;' : ''}
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    `;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transition = 'opacity 0.3s';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

function showFeishuLink(url) {
    // 显示飞书直达链接提示
    const box = document.createElement('div');
    box.style.cssText = `
        position: fixed; bottom: 80px; right: 24px; padding: 16px 20px;
        border-radius: 12px; font-size: 14px;
        background: white; color: var(--gray-800);
        box-shadow: 0 4px 20px rgba(0,0,0,0.15);
        z-index: 300; animation: slideIn 0.3s ease;
        border: 1px solid #E2E8F0; max-width: 360px;
    `;
    box.innerHTML = `
        <div style="font-weight:600;margin-bottom:8px;">📤 已同步到飞书</div>
        <a href="${url}" target="_blank" style="color:#3370FF;text-decoration:underline;word-break:break-all;">
            🔗 点击打开多维表格
        </a>
        <div style="font-size:12px;color:#94A3B8;margin-top:6px;">
            或复制链接到浏览器打开
        </div>
        <button onclick="this.parentElement.remove()" style="margin-top:8px;padding:4px 12px;border:1px solid #E2E8F0;border-radius:6px;background:white;cursor:pointer;font-size:12px;">关闭</button>
    `;
    document.body.appendChild(box);
    setTimeout(() => {
        if (box.parentElement) {
            box.style.opacity = '0';
            box.style.transition = 'opacity 0.3s';
            setTimeout(() => box.remove(), 300);
        }
    }, 15000);
}

// ─── 飞书同步函数 ───

function loadFeishuStatus() {
    const statusEl = document.getElementById('feishu-status');
    if (!statusEl) return;
    fetch('/feishu/status')
        .then(r => r.json())
        .then(data => {
            if (data.configured) {
                statusEl.style.display = 'block';
                statusEl.style.color = '#059669';
                statusEl.innerHTML = '✅ 飞书已配置' +
                    (data.has_bitable ? '，多维表格已创建' : '，同步知识点时将自动创建');
            } else {
                statusEl.style.display = 'block';
                statusEl.style.color = '#94A3B8';
                statusEl.innerHTML = 'ℹ️ 配置飞书后可一键同步到多维表格';
            }
        })
        .catch(() => {});
}

function syncToFeishu(type, sessionId, btn) {
    const endpoints = {
        knowledge: '/feishu/sync/knowledge/',
        exercise: '/feishu/sync/exercise/',
        status: '/feishu/sync/status/'
    };

    const endpoint = endpoints[type];
    if (!endpoint) return;

    // 检查飞书配置
    fetch('/feishu/status')
        .then(r => r.json())
        .then(status => {
            if (!status.configured) {
                showToast('请先在 ⚙️ 设置 中配置飞书 App ID 和 App Secret', 'error');
                document.getElementById('settings-btn').click();
                return;
            }

            if (btn) {
                btn.disabled = true;
                btn.textContent = '⏳ 同步中...';
            }

            fetch(endpoint + sessionId, { method: 'POST' })
                .then(r => r.json())
                .then(data => {
                    if (data.success) {
                        const msg = type === 'knowledge'
                            ? `✅ 已同步 ${data.count || ''} 条知识点！`
                            : `✅ ${data.message || '同步成功！'}`;
                        showToast(msg, 'success');

                        // 如果有飞书链接，显示可点击的提示
                        if (data.url) {
                            showFeishuLink(data.url);
                        }
                    } else {
                        showToast('❌ ' + (data.error || '同步失败'), 'error');
                    }
                })
                .catch(() => showToast('❌ 网络错误，请重试', 'error'))
                .finally(() => {
                    if (btn) {
                        btn.disabled = false;
                        btn.textContent = getBtnText(type);
                    }
                });
        });
}

function getBtnText(type) {
    const texts = {
        knowledge: '📤 同步到飞书',
        exercise: '📤 同步错题到飞书',
        status: '📤 同步学情到飞书'
    };
    return texts[type] || '📤 同步';
}

// 动态添加动画样式
const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from { transform: translateX(100px); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
`;
document.head.appendChild(style);
