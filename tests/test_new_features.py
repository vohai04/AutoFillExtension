"""Tests for new capabilities: date filling, question auto-repair, and portal list auto-navigation."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MOCK = """
window.testState = {isRunning:true, activeTabId:1, runId:'test', targetCount:2, currentCount:0, completedSurveyKeys:[]};
window.testListeners = [];
window.chrome = {
 runtime: {onMessage:{addListener(){}},sendMessage(message, callback) {
   if (message.type === 'GET_RUN_CONTEXT') callback({...testState});
   else if (message.type === 'GET_AI_ANSWER') callback({answer:'Ý kiến AI sinh viên: mình thấy rất hữu ích.'});
   else callback({ok:true});
 }},
 storage: {
  local: {
   get(keys, callback) {callback({...testState});},
   set(values, callback) {
    const changes = {}; for (const key in values) changes[key] = {oldValue:testState[key],newValue:values[key]};
    Object.assign(testState,values); testListeners.forEach(fn=>fn(changes,'local')); callback?.();
   }
  }, onChanged: {addListener(fn) {testListeners.push(fn);}}
 }
};
"""

def inject(page, html, running=True):
    page.route('https://survey.test/**', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://survey.test/start')
    page.evaluate(MOCK if running else MOCK.replace('isRunning:true', 'isRunning:false'))
    page.add_script_tag(path=str(ROOT / 'content.js'))

def test_date_and_auto_repair(page):
    """Test date filling with placeholder and auto-repairing missed questions."""
    html = """<main>
      <h1>Định hướng nghề nghiệp</h1>
      <div class="question" id="q1">
        <h2>1. Ngày tốt nghiệp</h2>
        <input type="text" id="gradDate" placeholder="mm/dd/yyyy">
      </div>
      <div class="question" id="q2">
        <h2>2. Định hướng *</h2>
        <label><input type="radio" name="career" value="a"> Rất rõ</label>
        <label><input type="radio" name="career" value="b"> Chưa rõ</label>
      </div>
      <button id="submit">Hoàn thành</button>
    </main>
    <script>
      window.submitted = false;
      document.querySelector('#submit').onclick = () => {
        const d = document.querySelector('#gradDate').value;
        const c = document.querySelector('input[name="career"]:checked');
        if (!d || !c) {
          const err = document.createElement('div');
          err.className = 'error-message';
          err.textContent = 'Câu hỏi bắt buộc chưa trả lời';
          document.querySelector('#q2').append(err);
          return;
        }
        window.submitted = true;
        document.querySelector('main').innerHTML = '<h1>Cảm ơn bạn đã hoàn thành khảo sát</h1>';
      };
    </script>"""
    inject(page, html)
    page.wait_for_function('testState.currentCount === 1', timeout=10000)
    assert page.evaluate('window.submitted') is True
    print('PASS test_date_and_auto_repair')

def test_portal_list_and_next_survey(page):
    """Test navigating to next undone survey on survey portal."""
    html = """<main>
      <h1>Danh sách khảo sát</h1>
      <div class="survey-card" id="card1">
        <h3>Khảo sát 1</h3>
        <span class="badge">Đã làm</span>
        <button disabled>Đã hoàn thành</button>
      </div>
      <div class="survey-card" id="card2">
        <h3>Khảo sát 2</h3>
        <button id="btnStart" onclick="startSurvey2()">Làm ngay</button>
      </div>
    </main>
    <script>
      function startSurvey2() {
        document.querySelector('main').innerHTML = `
          <h1>Khảo sát 2</h1>
          <label><input type="radio" name="q2" value="yes"> Đồng ý</label>
          <button id="finish" onclick="finishSurvey2()">Nộp bài</button>
        `;
      }
      function finishSurvey2() {
        document.querySelector('main').innerHTML = '<h1>Cảm ơn bạn đã hoàn thành khảo sát</h1>';
      }
    </script>"""
    page.route('https://www.rescom.io.vn/explore', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://www.rescom.io.vn/explore')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.currentCount === 1', timeout=15000)
    assert page.evaluate('testState.currentCount') == 1
    print('PASS test_portal_list_and_next_survey')

def test_skip_google_forms_and_cancel(page):
    """Test skipping Google Forms cards on list page and auto-canceling if on Google Form bridge page."""
    html = """<main>
      <h1>Danh sách khảo sát</h1>
      <div class="survey-card" id="cardGF">
        <span class="badge">Google Forms</span>
        <h3>Khảo sát chất lượng</h3>
        <button id="btnGF" onclick="alert('Should not be clicked!')">Bắt đầu</button>
      </div>
      <div class="survey-card" id="cardNative">
        <span class="badge">Trong Rescom</span>
        <h3>Khảo sát người tiêu dùng</h3>
        <button id="btnNative" onclick="startNative()">Bắt đầu</button>
      </div>
    </main>
    <script>
      function startNative() {
        document.querySelector('main').innerHTML = `
          <h1>Khảo sát người tiêu dùng</h1>
          <label><input type="radio" name="c" value="1"> Rất tốt</label>
          <button id="submit" onclick="finishNative()">Hoàn thành</button>
        `;
      }
      function finishNative() {
        document.querySelector('main').innerHTML = '<h1>Cảm ơn bạn đã hoàn thành khảo sát</h1>';
      }
    </script>"""
    page.route('https://www.rescom.io.vn/marketplace', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://www.rescom.io.vn/marketplace')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.currentCount === 1', timeout=15000)
    assert page.evaluate('testState.currentCount') == 1
    print('PASS test_skip_google_forms_and_cancel')

def test_checkbox_selection_limits(page):
    """Test respecting max checkbox limits (e.g. choose at most 3) and auto-unchecking excess."""
    html = """<main>
      <div role="listitem" class="question-container">
        <h2>Bạn muốn RESCOM cải thiện điều gì nhất? (chọn tối đa 3) *</h2>
        <div id="err" class="error-message" style="display:none; color:red">Phải chọn nhiều nhất 3 tùy chọn</div>
        <div class="options">
          <label><input type="checkbox" name="improve" value="1"> Giao diện</label>
          <label><input type="checkbox" name="improve" value="2"> Tốc độ tải trang</label>
          <label><input type="checkbox" name="improve" value="3"> Tìm kiếm khảo sát</label>
          <label><input type="checkbox" name="improve" value="4"> Cơ chế điểm thưởng</label>
          <label><input type="checkbox" name="improve" value="5"> Đăng và quản lý khảo sát</label>
          <label><input type="checkbox" name="improve" value="6"> Trải nghiệm trên điện thoại</label>
          <label><input type="checkbox" name="improve" value="7"> Sửa lỗi phát sinh</label>
          <label><input type="checkbox" name="improve" value="8"> Mục khác</label>
        </div>
      </div>
      <button id="submit" onclick="submitForm()">Gửi</button>
    </main>
    <script>
      function submitForm() {
        const checkedBoxes = Array.from(document.querySelectorAll('input[type="checkbox"]:checked'));
        if (checkedBoxes.length > 3) {
          document.querySelector('#err').style.display = 'block';
          return;
        }
        if (checkedBoxes.length === 0) {
          document.querySelector('#err').textContent = 'Vui lòng chọn ít nhất 1 phương án';
          document.querySelector('#err').style.display = 'block';
          return;
        }
        document.querySelector('main').innerHTML = '<h1>Your response has been recorded</h1>';
      }
    </script>"""
    page.route('https://survey.test/checkbox-limits', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://survey.test/checkbox-limits')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.currentCount === 1', timeout=15000)
    assert page.evaluate('testState.currentCount') == 1
    print('PASS test_checkbox_selection_limits')

def test_survey_with_google_forms_option(page):
    """Test that a survey question having an option named 'Google Forms' is NOT falsely treated as a Google Form bridge."""
    html = """<main>
      <h1>Khảo sát công cụ</h1>
      <div role="listitem">
        <h3>3. Phương pháp thu thập dữ liệu bạn quen thuộc nhất là gì? *</h3>
        <div id="errRadio" style="display:none;color:red">Vui lòng chọn một đáp án.</div>
        <label class="choice-card"><input type="radio" name="method" value="online"><svg><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10"></path></svg> Bảng hỏi online</label>
        <label class="choice-card"><input type="radio" name="method" value="interview"><svg><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10"></path></svg> Phỏng vấn trực tiếp</label>
      </div>
      <div role="listitem">
        <h3>4. Bạn đã dùng công cụ nào để tạo bảng hỏi? *</h3>
        <div id="errCb" style="display:none;color:red">Vui lòng chọn ít nhất một đáp án.</div>
        <label class="choice-card"><input type="checkbox" name="tool" value="gf"><svg><path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14"></path></svg> Google Forms</label>
        <label class="choice-card"><input type="checkbox" name="tool" value="ms"><svg><path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14"></path></svg> Microsoft Forms</label>
        <label class="choice-card"><input type="checkbox" name="tool" value="rescom"><svg><path d="M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14"></path></svg> RESCOM</label>
      </div>
      <button id="btnSubmit" onclick="submit()">Tiếp tục</button>
    </main>
    <script>
      function submit() {
        const r = document.querySelector('input[type="radio"]:checked');
        const c = document.querySelector('input[type="checkbox"]:checked');
        if (!r) { document.querySelector('#errRadio').style.display = 'block'; return; }
        if (!c) { document.querySelector('#errCb').style.display = 'block'; return; }
        document.querySelector('main').innerHTML = '<h1>Cảm ơn bạn đã hoàn thành khảo sát</h1>';
      }
    </script>"""
    page.route('https://www.rescom.io.vn/attempts/4938c177-2cc1-4841-99c5-0fc2b137d60a', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://www.rescom.io.vn/attempts/4938c177-2cc1-4841-99c5-0fc2b137d60a')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.currentCount === 1', timeout=15000)
    assert page.evaluate('testState.currentCount') == 1
    print('PASS test_survey_with_google_forms_option')

def test_google_form_bridge_cancel(page):
    """Test that Google Forms bridge attempt page triggers cancel and safe redirect without ReferenceError."""
    html = """<main>
      <h1>Khảo sát chất lượng của hệ thống Rescom</h1>
      <button id="btnOpen">Mở Google Form</button>
      <button id="btnCancel" onclick="window.cancelled=true">Huỷ lượt làm</button>
      <input type="text" placeholder="Nhập mã 6 số">
    </main>"""
    page.route('https://www.rescom.io.vn/attempts/971b37d6-cbc5-424d-a137-8c97f3bc6860/google-form', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://www.rescom.io.vn/attempts/971b37d6-cbc5-424d-a137-8c97f3bc6860/google-form')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    # Expect it to click cancel button
    page.wait_for_function('window.cancelled === true', timeout=15000)
    assert page.evaluate('window.cancelled') is True
    print('PASS test_google_form_bridge_cancel')

def test_adjacent_checkbox_questions_no_stall(page):
    """Test adjacent checkbox questions (e.g. Q3 and Q4 both having checkboxes) do not stall or get skipped."""
    html = """<main>
      <h1>Khảo sát sở thích game</h1>
      <div class="rounded-xl border border-gray-200 p-6 mb-4">
        <p class="font-medium text-gray-900">3. Bạn thường chơi game vào thời gian nào? *</p>
        <div class="grid grid-cols-2">
          <label class="choice-card checked"><input type="checkbox" name="q3" value="weekend" checked> Cuối tuần</label>
          <label class="choice-card"><input type="checkbox" name="q3" value="night"> Ban đêm</label>
        </div>
      </div>
      <div class="rounded-xl border border-gray-200 p-6 mb-4">
        <p class="font-medium text-gray-900">4. Bạn thích những thể loại game nào? *</p>
        <div id="errQ4" class="error-message" style="display:none; color:red">Vui lòng chọn ít nhất một đáp án.</div>
        <div class="grid grid-cols-2">
          <label class="choice-card"><input type="checkbox" name="q4" value="moba"> MOBA</label>
          <label class="choice-card"><input type="checkbox" name="q4" value="fps"> Bắn súng</label>
          <label class="choice-card"><input type="checkbox" name="q4" value="rpg"> Nhập vai</label>
          <label class="choice-card"><input type="checkbox" name="q4" value="strategy"> Chiến thuật</label>
        </div>
      </div>
      <button id="btnNext" onclick="submit()">Tiếp tục →</button>
    </main>
    <script>
      function submit() {
        const q4Checked = Array.from(document.querySelectorAll('input[name="q4"]:checked'));
        if (q4Checked.length === 0) {
          document.querySelector('#errQ4').style.display = 'block';
          return;
        }
        document.querySelector('main').innerHTML = '<h1>Cảm ơn bạn đã hoàn thành khảo sát</h1>';
      }
    </script>"""
    page.route('https://www.rescom.io.vn/attempts/game-survey', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://www.rescom.io.vn/attempts/game-survey')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.currentCount === 1', timeout=15000)
    assert page.evaluate('testState.currentCount') == 1
    print('PASS test_adjacent_checkbox_questions_no_stall')

def test_google_forms_stops_before_submit(page):
    """Test multi-page Google Forms fills pages & clicks Next, but STOPS before clicking Submit."""
    html = """<main>
      <h1>Khảo sát Google Forms</h1>
      <div id="pageContent">
        <div role="listitem">
          <div role="heading">1. Bạn học năm mấy? *</div>
          <label><input type="radio" name="year" value="1"> Năm 1</label>
          <label><input type="radio" name="year" value="2"> Năm 2</label>
        </div>
      </div>
      <div id="navButtons">
        <button id="btnNext" jsname="OCpkoe" onclick="goPage2()">Tiếp</button>
      </div>
    </main>
    <script>
      window.submitted = false;
      window.nextClicked = false;
      function goPage2() {
        window.nextClicked = true;
        document.querySelector('#pageContent').innerHTML = `
          <div role="listitem">
            <div role="heading">2. Bạn muốn góp ý gì? *</div>
            <label><input type="checkbox" name="improve" value="ui"> Giao diện</label>
            <label><input type="checkbox" name="improve" value="speed"> Tốc độ</label>
            <textarea required></textarea>
          </div>`;
        document.querySelector('#navButtons').innerHTML = `
          <button id="btnBack" jsname="GeGHKb">Quay lại</button>
          <button id="btnSubmit" jsname="M2UYVd" onclick="window.submitted=true; document.querySelector('main').innerHTML='<h1>Câu trả lời của bạn đã được ghi lại</h1>'">Gửi</button>`;
      }
    </script>"""
    page.route('https://docs.google.com/forms/d/e/test-form/viewform', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://docs.google.com/forms/d/e/test-form/viewform')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.isRunning === false', timeout=15000)
    assert page.evaluate('window.nextClicked') is True
    assert page.evaluate('window.submitted') is False
    assert page.evaluate('!!document.querySelector("input[name=improve]:checked")') is True
    assert page.evaluate('Boolean(document.querySelector("textarea").value.trim())') is True
    assert 'kiểm tra' in page.evaluate('testState.botStatus').lower()
    print('PASS test_google_forms_stops_before_submit')

def test_external_survey_stops_before_submit(page):
    """Test any other external survey (e.g. Microsoft Forms) fills all questions and STOPS before clicking Submit."""
    html = """<main>
      <h1>Microsoft Forms Survey</h1>
      <div role="listitem">
        <h3>1. Đánh giá chung *</h3>
        <label><input type="radio" name="rating" value="5"> Rất hài lòng</label>
        <label><input type="radio" name="rating" value="4"> Hài lòng</label>
      </div>
      <div role="listitem">
        <h3>2. Chọn tối đa 2 mục (chọn tối đa 2) *</h3>
        <label><input type="checkbox" name="opts" value="a"> A</label>
        <label><input type="checkbox" name="opts" value="b"> B</label>
        <label><input type="checkbox" name="opts" value="c"> C</label>
      </div>
      <button id="submitBtn" onclick="window.submitted=true">Gửi</button>
    </main>
    <script>window.submitted = false;</script>"""
    page.route('https://forms.office.com/r/external-test', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://forms.office.com/r/external-test')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.isRunning === false', timeout=15000)
    assert page.evaluate('window.submitted') is False
    assert page.evaluate('!!document.querySelector("input[name=rating]:checked")') is True
    assert page.evaluate('document.querySelectorAll("input[name=opts]:checked").length <= 2') is True
    assert page.evaluate('document.querySelectorAll("input[name=opts]:checked").length >= 1') is True
    assert 'kiểm tra' in page.evaluate('testState.botStatus').lower()
    print('PASS test_external_survey_stops_before_submit')

def test_checkbox_all_selected_reduces_to_2_from_error(page):
    """Test when all checkboxes are selected and error says 'Chỉ được chọn 2' / 'Yêu cầu chọn 2', bot reads error & reduces to 2."""
    html = """<main>
      <h1>Khảo sát chủ đề</h1>
      <div class="rounded-xl border p-4">
        <p>1. Bạn quan tâm đến những chủ đề nào? *</p>
        <div class="options-list">
          <div class="flex"><input type="checkbox" name="topic" value="1" checked><span>Công nghệ</span></div>
          <div class="flex"><input type="checkbox" name="topic" value="2" checked><span>Kinh tế</span></div>
          <div class="flex"><input type="checkbox" name="topic" value="3" checked><span>Giáo dục</span></div>
          <div class="flex"><input type="checkbox" name="topic" value="4" checked><span>Sức khỏe</span></div>
          <div class="flex"><input type="checkbox" name="topic" value="5" checked><span>Du lịch</span></div>
          <div class="flex"><input type="checkbox" name="topic" value="6" checked><span>Âm nhạc</span></div>
        </div>
        <p id="errTopic" style="display:none; color: rgb(220, 38, 38);">Yêu cầu chọn 2 lựa chọn!</p>
      </div>
      <button id="btnNext" onclick="submitTopics()">Tiếp tục →</button>
    </main>
    <script>
      function submitTopics() {
        const n = document.querySelectorAll('input[name="topic"]:checked').length;
        if (n !== 2) {
          document.querySelector('#errTopic').style.display = 'block';
          return;
        }
        document.querySelector('main').innerHTML = '<h1>Cảm ơn bạn đã hoàn thành khảo sát</h1>';
      }
    </script>"""
    page.route('https://www.rescom.io.vn/attempts/topic-limit', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://www.rescom.io.vn/attempts/topic-limit')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.currentCount === 1', timeout=15000)
    assert page.evaluate('testState.currentCount') == 1
    print('PASS test_checkbox_all_selected_reduces_to_2_from_error')

def test_checkbox_vague_error_steps_down_from_all(page):
    """Test when all checkboxes are selected and error has NO number ('Lựa chọn không hợp lệ'), bot steps down and recovers."""
    html = """<main>
      <h1>Khảo sát kỹ năng</h1>
      <div class="rounded-xl border p-4">
        <p>1. Chọn kỹ năng phù hợp *</p>
        <label><input type="checkbox" name="skill" value="1" checked> A</label>
        <label><input type="checkbox" name="skill" value="2" checked> B</label>
        <label><input type="checkbox" name="skill" value="3" checked> C</label>
        <label><input type="checkbox" name="skill" value="4" checked> D</label>
        <label><input type="checkbox" name="skill" value="5" checked> E</label>
        <p id="errSkill" style="display:none; color: rgb(220, 38, 38);">Lựa chọn không hợp lệ</p>
      </div>
      <button id="btnSubmit" onclick="submitSkill()">Hoàn thành</button>
    </main>
    <script>
      function submitSkill() {
        const n = document.querySelectorAll('input[name="skill"]:checked').length;
        if (n === 0 || n > 2) {
          document.querySelector('#errSkill').style.display = 'block';
          return;
        }
        document.querySelector('main').innerHTML = '<h1>Cảm ơn bạn đã hoàn thành khảo sát</h1>';
      }
    </script>"""
    page.route('https://www.rescom.io.vn/attempts/skill-vague', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://www.rescom.io.vn/attempts/skill-vague')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.currentCount === 1', timeout=15000)
    assert page.evaluate('testState.currentCount') == 1
    print('PASS test_checkbox_vague_error_steps_down_from_all')

def test_checkbox_exclusive_conflict_repairs(page):
    """Test that checking an exclusive option ('Không chơi') alongside regular options auto-repairs cleanly."""
    html = """<main>
      <h1>Khảo sát game</h1>
      <div class="rounded-xl border p-4">
        <p>4. Bạn thích những thể loại game nào? *</p>
        <label><input type="checkbox" name="game" value="moba" checked> MOBA</label>
        <label><input type="checkbox" name="game" value="fps"> Bắn súng</label>
        <label><input type="checkbox" name="game" value="none" checked> Không chơi</label>
        <p id="errGame" class="text-red-500" style="display:none">Không thể chọn 'Không chơi' cùng đáp án khác</p>
      </div>
      <button id="btnSubmit" onclick="submitGame()">Tiếp tục</button>
    </main>
    <script>
      function submitGame() {
        const checked = Array.from(document.querySelectorAll('input[name="game"]:checked')).map(e => e.value);
        if (checked.length === 0 || (checked.includes('none') && checked.length > 1)) {
          document.querySelector('#errGame').style.display = 'block';
          return;
        }
        document.querySelector('main').innerHTML = '<h1>Cảm ơn bạn đã hoàn thành khảo sát</h1>';
      }
    </script>"""
    page.route('https://www.rescom.io.vn/attempts/game-exclusive', lambda route: route.fulfill(body=html, content_type='text/html; charset=utf-8'))
    page.goto('https://www.rescom.io.vn/attempts/game-exclusive')
    page.evaluate(MOCK.replace("targetCount:2", "targetCount:1"))
    page.add_script_tag(path=str(ROOT / 'content.js'))
    page.wait_for_function('testState.currentCount === 1', timeout=15000)
    assert page.evaluate('testState.currentCount') == 1
    print('PASS test_checkbox_exclusive_conflict_repairs')

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for fn in [
        test_date_and_auto_repair,
        test_portal_list_and_next_survey,
        test_skip_google_forms_and_cancel,
        test_checkbox_selection_limits,
        test_survey_with_google_forms_option,
        test_google_form_bridge_cancel,
        test_adjacent_checkbox_questions_no_stall,
        test_google_forms_stops_before_submit,
        test_external_survey_stops_before_submit,
        test_checkbox_all_selected_reduces_to_2_from_error,
        test_checkbox_vague_error_steps_down_from_all,
        test_checkbox_exclusive_conflict_repairs,
    ]:
        page = browser.new_page()
        fn(page)
        page.close()

    browser.close()
