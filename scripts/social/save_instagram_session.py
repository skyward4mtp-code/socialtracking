"""Local private form for importing the user's already authenticated Instagram session."""
import re
import sys
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.tmp/ig-setup-packages'))
from setup_instagram import github_token, github_api, save_session, SetupError, REPOSITORY
from sources import UA

def manual_session(sessionid, csrf, user_agent=''):
    values = {}
    for name, raw in [('sessionid', sessionid), ('csrftoken', csrf)]:
        value = raw.strip().removeprefix(name + '=').strip()
        if not value or not re.fullmatch(r'[A-Za-z0-9%._~+=:/-]+', value):
            raise SetupError('Giá trị ' + name + ' chưa hợp lệ. Chỉ dán cột Value, không dán toàn bộ dòng Cookie.')
        values[name] = value
    return {'cookie': f"csrftoken={values['csrftoken']}; sessionid={values['sessionid']}", 'ua': user_agent.strip() or UA}

def main(platform="Instagram"):
    if platform not in ("Instagram", "Threads"):
        raise SetupError("Unsupported platform")
    secret_name = "IG_SESSION" if platform == "Instagram" else "THREADS_SESSION"
    domain = "instagram.com" if platform == "Instagram" else "threads.com"
    import tkinter as tk
    from tkinter import ttk, messagebox
    window = tk.Tk()
    window.title('Skyward · Lưu phiên ' + platform)
    window.geometry('680x620')
    window.minsize(660, 580)
    frame = ttk.Frame(window, padding=24)
    frame.pack(fill='both', expand=True)
    ttk.Label(frame, text='Dùng phiên ' + platform + ' đang đăng nhập trong Chrome', font=('Segoe UI', 14, 'bold'), wraplength=600).pack(anchor='w')
    instructions = ('Đăng nhập ' + platform + ' trong Chrome, rồi mở trang Skyward:\n'
                    'F12 → Application → Storage → Cookies → https://www.' + domain + '\n'
                    'Sao chép cột Value của sessionid và csrftoken vào hai ô dưới đây.\n'
                    'Không gửi các giá trị này vào chat hoặc chụp ảnh cột Value.')
    ttk.Label(frame, text=instructions, wraplength=600, justify='left').pack(anchor='w', pady=(12, 16))
    entries = {}
    for name in ['sessionid', 'csrftoken']:
        ttk.Label(frame, text=name).pack(anchor='w')
        entry = ttk.Entry(frame, show='•', width=80)
        entry.pack(fill='x', pady=(3, 10))
        entries[name] = entry
    ttk.Label(frame, text='User-Agent (không bắt buộc)').pack(anchor='w')
    agent = ttk.Entry(frame, width=80)
    agent.pack(fill='x', pady=(3, 10))
    ttk.Label(frame, text='Chỉ gửi tới GitHub Actions secret ' + secret_name + ' của:\n' + REPOSITORY,
              wraplength=600, justify='left').pack(anchor='w', pady=(4, 10))
    status = tk.StringVar(value='Phiên chưa được lưu. Các ô được che và không ghi ra file.')
    ttk.Label(frame, textvariable=status, wraplength=600).pack(anchor='w', pady=(0, 12))

    def submit():
        try:
            session = manual_session(entries['sessionid'].get(), entries['csrftoken'].get(), agent.get())
        except SetupError as error:
            messagebox.showerror('Chưa lưu phiên', str(error), parent=window)
            return
        if not messagebox.askyesno('Xác nhận lưu phiên',
                'Cho phép workflow của ' + REPOSITORY + ' dùng phiên ' + platform + ' này để đọc số liệu?\n\n'
                'Phiên được mã hóa bằng khóa GitHub trước khi gửi. Mật khẩu không được yêu cầu.', parent=window):
            return
        button.configure(state='disabled')
        status.set('Đang lưu phiên và bắt đầu cập nhật…')
        def worker():
            failure = None
            try:
                token = github_token()
                save_session(token, session, secret_name)
                github_api(token, '/actions/workflows/social.yml/dispatches', 'POST', {'ref': 'main'})
            except SetupError as error:
                failure = str(error)
            except Exception as error:
                failure = 'Chưa hoàn tất: ' + type(error).__name__ + '. Không in cookie/token.'
            def finish():
                button.configure(state='normal')
                if failure:
                    status.set('Chưa xác nhận hoàn tất. Có thể thử lại với cùng phiên.')
                    messagebox.showerror('Kết nối chưa hoàn tất', failure, parent=window)
                else:
                    for entry in entries.values():
                        entry.delete(0, 'end')
                    status.set('Đã lưu ' + secret_name + ' và khởi chạy workflow.')
                    messagebox.showinfo('Đã lưu phiên ' + platform, 'Quay lại Codex và nhắn “đã lưu phiên ' + platform + '” để kiểm tra kết quả trên web.', parent=window)
            window.after(0, finish)
        Thread(target=worker, daemon=True).start()
    button = ttk.Button(frame, text='Lưu phiên vào GitHub và cập nhật web', command=submit)
    button.pack(anchor='w')
    window.mainloop()

if __name__ == '__main__':
    main()
