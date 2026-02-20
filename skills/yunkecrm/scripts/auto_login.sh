#!/usr/bin/env bash
# CRM 自动登录脚本
# 使用 agent-browser 实现 CRM 系统的自动登录

set -e  # 遇到错误立即退出

# ========================================
# 配置变量（从环境变量或配置文件读取）
# ========================================
LOGIN_URL="${CRM_LOGIN_URL:-https://crm.yunkecn.com/account/login}"
USERNAME="${CRM_USERNAME}"
PASSWORD="${CRM_PASSWORD}"

# ========================================
# 辅助函数
# ========================================

# 重试机制
retry_command() {
    local max_attempts=3
    local attempt=1
    local delay=2
    
    while [ $attempt -le $max_attempts ]; do
        echo "[尝试 $attempt/$max_attempts] $@"
        if "$@"; then
            return 0
        fi
        
        if [ $attempt -lt $max_attempts ]; then
            echo "失败，${delay}秒后重试..."
            sleep $delay
        fi
        
        attempt=$((attempt + 1))
    done
    
    echo "❌ 命令执行失败（已重试 $max_attempts 次）: $@"
    return 1
}

# 检查页面是否加载完成
check_page_loaded() {
    local url="$1"
    local timeout=10
    local elapsed=0
    
    echo "⏳ 等待页面加载完成..."
    
    while [ $elapsed -lt $timeout ]; do
        if agent-browser snapshot --json 2>/dev/null | grep -q "url"; then
            echo "✅ 页面加载完成"
            return 0
        fi
        sleep 1
        elapsed=$((elapsed + 1))
    done
    
    echo "⚠️  页面加载超时（${timeout}秒），继续执行..."
    return 0
}

# ========================================
# 主登录流程
# ========================================

main() {
    echo "=========================================="
    echo "🔐 CRM 系统自动登录"
    echo "=========================================="
    echo ""
    
    # 检查必需变量
    if [ -z "$USERNAME" ] || [ -z "$PASSWORD" ]; then
        echo "❌ 错误：未配置登录凭据"
        echo "请在配置文件中设置 CRM_USERNAME 和 CRM_PASSWORD"
        exit 1
    fi
    
    echo "📍 登录地址: $LOGIN_URL"
    echo "👤 用户名: $USERNAME"
    echo ""
    
    # Step 1: 访问登录页面
    echo "📍 [1/5] 访问登录页面..."
    if ! retry_command agent-browser goto "$LOGIN_URL"; then
        echo "❌ 无法访问登录页面"
        exit 1
    fi
    check_page_loaded "$LOGIN_URL"
    
    # Step 2: 获取页面快照，解析表单元素
    echo "📸 [2/5] 分析登录表单..."
    snapshot=$(agent-browser snapshot --json 2>/dev/null || echo '{}')
    
    # 查找用户名输入框（常见的 name/id/placeholder 属性）
    username_ref=$(echo "$snapshot" | node -e "
        const snapshot = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const inputs = snapshot.elements?.filter(el => 
            el.tag === 'input' && 
            (el.attributes?.type === 'text' || 
             el.attributes?.type === 'tel' ||
             el.attributes?.name?.includes('user') ||
             el.attributes?.name?.includes('phone') ||
             el.attributes?.placeholder?.includes('手机') ||
             el.attributes?.placeholder?.includes('账号'))
        ) || [];
        console.log(inputs[0]?.ref || '');
    " 2>/dev/null || echo "")
    
    # 查找密码输入框
    password_ref=$(echo "$snapshot" | node -e "
        const snapshot = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const inputs = snapshot.elements?.filter(el => 
            el.tag === 'input' && 
            el.attributes?.type === 'password'
        ) || [];
        console.log(inputs[0]?.ref || '');
    " 2>/dev/null || echo "")
    
    # 查找登录按钮
    submit_ref=$(echo "$snapshot" | node -e "
        const snapshot = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const buttons = snapshot.elements?.filter(el => 
            (el.tag === 'button' || el.attributes?.type === 'submit') &&
            (el.text?.includes('登录') || 
             el.text?.includes('登入') ||
             el.text?.includes('Login'))
        ) || [];
        console.log(buttons[0]?.ref || '');
    " 2>/dev/null || echo "")
    
    if [ -z "$username_ref" ] || [ -z "$password_ref" ]; then
        echo "⚠️  无法自动识别登录表单元素"
        echo "用户名输入框: $username_ref"
        echo "密码输入框: $password_ref"
        echo "登录按钮: $submit_ref"
        echo ""
        echo "尝试通过通用选择器定位..."
        
        # 备用方案：使用通用选择器
        username_ref="input[type='text']:first"
        password_ref="input[type='password']:first"
        submit_ref="button:contains('登录')"
    fi
    
    echo "✅ 表单元素识别完成"
    
    # Step 3: 填写用户名
    echo "📝 [3/5] 填写用户名..."
    if ! retry_command agent-browser fill "$username_ref" "$USERNAME"; then
        echo "❌ 填写用户名失败"
        exit 1
    fi
    sleep 0.5
    
    # Step 4: 填写密码
    echo "🔒 [4/5] 填写密码..."
    if ! retry_command agent-browser fill "$password_ref" "$PASSWORD"; then
        echo "❌ 填写密码失败"
        exit 1
    fi
    sleep 0.5
    
    # Step 5: 点击登录按钮
    echo "🚀 [5/5] 提交登录..."
    if [ -n "$submit_ref" ]; then
        if ! retry_command agent-browser click "$submit_ref"; then
            echo "⚠️  点击登录按钮失败，尝试按回车提交..."
            agent-browser press "Enter" || true
        fi
    else
        echo "⚠️  未找到登录按钮，尝试按回车提交..."
        agent-browser press "Enter" || true
    fi
    
    # 等待登录完成
    echo "⏳ 等待登录完成..."
    sleep 3
    
    # 验证登录状态
    current_url=$(agent-browser snapshot --json 2>/dev/null | grep -o '"url":"[^"]*"' | cut -d'"' -f4 || echo "")
    
    if [[ "$current_url" != *"/account/login"* ]]; then
        echo ""
        echo "=========================================="
        echo "✅ 登录成功！"
        echo "当前页面: $current_url"
        echo "=========================================="
        return 0
    else
        echo ""
        echo "=========================================="
        echo "⚠️  登录状态未确认"
        echo "当前仍在登录页面，可能需要验证码或其他操作"
        echo "当前页面: $current_url"
        echo "=========================================="
        return 1
    fi
}

# 执行主流程
main "$@"
