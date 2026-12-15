# Skyward · Social Tracking

Theo dõi Facebook, Instagram, Threads, TikTok và X của Skyward, bằng cùng phương pháp đọc trang công khai/khung nhúng với [trang tham khảo](https://github.com/lehanrilee/SonTung-tracking). Bộ đọc nguồn và ghi công: [PROVENANCE](scripts/social/PROVENANCE.md).

## Tự cập nhật

GitHub Actions chạy khoảng mỗi 15 phút, lưu lịch sử SQLite và JSON trên nhánh `social-data`, sau đó đăng website lên GitHub Pages. GitHub có thể chạy trễ; trên web luôn ghi thời gian từng số liệu. Có thể chạy tay tại Actions → Skyward social → Run workflow. Cần bật Pages với Source = GitHub Actions.

Lần đầu dùng lịch sử thật ban đầu từ Facebook và Threads. Từng nền tảng lỗi độc lập: giữ số gần nhất, đánh dấu cũ; chưa từng đọc được thì hiển thị —. Số làm tròn có ≈ và không dùng tính tăng trưởng. Lưu một điểm mỗi giờ, hiển thị tối đa 1000 điểm gần nhất. Nút Làm mới tải bản xuất gần nhất, không gửi yêu cầu thu thập tới mạng xã hội.

## Nguồn giống trang mẫu

| Nền tảng | Phương pháp |
| --- | --- |
| Facebook | Story JSON từ trang chính và permalink đã xác minh; gộp theo post ID, sắp theo ngày đăng, lấy 5 bài gồm cả Reels; cuộn browser dự phòng |
| Instagram | Website khi có IG_SESSION; public embed khi chưa có (follower có thể làm tròn) |
| Threads | Gộp tab Threads và Media công khai; giữ 4 bài gốc hiện có theo lựa chọn của chủ web; loại ghim cũ, replies và repost |
| TikTok | Trang public + creator embed + video (video khoảng 2 giờ) |
| X | FxTwitter (follower) + website khi có X_SESSION (bài khoảng 30 phút) |

Instagram chính xác/bài gần đây và bài X cần GitHub Actions secrets `IG_SESSION` / `X_SESSION` của tài khoản phụ bạn quản lý. Cấu trúc giống trang mẫu: IG JSON `cookie`, `ua`; X thêm `bearer`. Không gửi cookie qua chat, không commit secrets. Phiên bị từ chối: nghỉ 3 giờ, thay phiên thì thử lại ngay. Khi không có phiên, vẫn thử các nguồn công khai. Không cần dịch vụ trả phí.

Nhánh `social-data` chỉ chứa chỉ số công khai; SQLite có fingerprint một chiều để nhận biết đổi phiên, không lưu cookie/token. Không lưu dữ liệu riêng vào nhánh này.

Facebook có thể chỉ nhúng một số bài trong phản hồi công khai. Web ghi rõ số bài đọc được, không khẳng định đã đọc đủ 5 bài. Không lấy số bình luận người dùng làm số của bài viết, không ghép chỉ số giữa các bài. Các số trong story JSON là số nguyên trực tiếp, không suy ra từ nhãn rút gọn. Instagram/X tiếp tục dùng nguồn công khai; chưa thiết lập phiên đăng nhập.

## Chạy trên máy

### Cập nhật web bằng tay trên Windows

Bấm đúp `cap-nhat-web.cmd`. Công cụ dùng Python và phiên GitHub đã đăng nhập trong Git Credential Manager để gọi workflow hiện có; không gọi Codex/AI, không cần nhập lại cookie. Nếu đã có lượt cập nhật đang chạy, công cụ chờ lượt đó thay vì gửi thêm. Giữ cửa sổ mở đến khi báo `DA CAP NHAT WEB`; kết quả liệt kê từng nền tảng và cảnh báo nguồn cũ/thiếu bài. Khi lỗi, cửa sổ giữ nguyên để đọc thông báo. Việc thu thập vẫn chạy trên GitHub Actions, dùng các secrets hiện có. Sau khi gửi lệnh, đóng cửa sổ CMD không hủy workflow trên GitHub. Máy cần có Python, Git và kết nối mạng.

Python 3.12+, Chrome (`CHROME_BIN` nếu cần). Bộ cuộn feed dự phòng dùng Playwright: `python -m pip install -r scripts/social/requirements.txt`, bật `SOCIAL_BROWSER=1`. Chrome dùng profile tạm, giữ sandbox. Không cần Playwright khi chỉ đọc HTTP.

```sh
python scripts/social/collect.py
python -m http.server 8788 --bind 127.0.0.1 --directory public
```

Mở http://127.0.0.1:8788/. `--http-only` tắt render nên một số nguồn có thể thiếu. SQLite local ở `.social-data/history.sqlite`, public JSON ở `public/data.json`. Tests: `python -m unittest discover -s scripts/social -p 'test_*.py'`.

## Cách tính

Tăng 24h/7d cần điểm lịch sử trước mốc đó (tối đa lệch 6 giờ). ER chỉ tính khi đủ các thành phần: Facebook reactions + comments + shares; Instagram likes + comments; TikTok likes + comments + shares; X likes + replies + reposts + quotes; Threads thêm shares. Thiếu chỉ số giữ null, không thay bằng 0. Thời gian bài và follower ghi riêng. Bài Facebook không có permalink đáng tin cậy dẫn về page. Không áp ngưỡng xếp hạng tài khoản nghệ sĩ lớn lên fanpage nhỏ.

Các URL trong `facebook-seed-links.json` đã được quan sát trên feed công khai, dùng để bắt đầu khám phá permalink, không chứa số liệu cố định. Mỗi lần chạy đọc lại story và chỉ số thực tế. Nếu chưa đủ 5 bài thì hiển thị đúng số đọc được. Bài mới từ trang chính được gộp với kết quả permalink, sắp theo ngày đăng. Có thể bỏ sót nếu nền tảng ngừng trả dữ liệu hoặc nhiều bài xuất hiện giữa hai lần đọc.

## Giao diện

Bản giao diện mô phỏng phong cách trang tham khảo: nền đen/đỏ, banner, hai font tiêu đề, bảng tổng quan, biểu đồ so sánh, ô chọn nền tảng và các thẻ chỉ số. Ảnh `cover-supercar.jpg`, `photo-social.jpg` và hai font lấy từ repository trang tham khảo, ghi công Lê Hân và các tác giả gốc. Font credits tại `public/fonts/FONTS.md`, dùng cho fanpage phi thương mại. Dữ liệu Skyward và bộ cập nhật vẫn độc lập.

## Thiết lập Instagram trên Windows

Chạy `ket-noi-instagram.cmd`: cài thư viện vào `.tmp/ig-setup-packages`, mở Chrome bằng profile tạm để chủ tài khoản tự đăng nhập/xác minh. Sau khi thấy trang chủ Instagram, quay lại cửa sổ lệnh, nhấn Enter, rồi nhập `LUU` để đồng ý lưu phiên vào GitHub Actions secret `IG_SESSION` của đúng repo này. Chương trình dùng phiên GitHub hiện có trong Git Credential Manager, mã hoá phiên bằng public key GitHub, không in hoặc lưu cookie/token/mật khẩu ra file. Sau đó tự chạy workflow để kiểm tra. Chrome mặc định đóng và phiên tạm bị huỷ sau thiết lập. Không nhập mật khẩu/cookie vào chat. Việc đăng nhập trong trình duyệt của Codex chỉ xác nhận tài khoản hoạt động, không tự chuyển phiên sang runner GitHub.

### Dùng phiên Chrome thường đã đăng nhập

Chạy `luu-phien-instagram.cmd`, không chạy lại luồng đăng nhập cũ. Trong Chrome đang ở instagram.com, mở DevTools (F12) → Application/Ứng dụng → Storage → Cookies → https://www.instagram.com. Chủ tài khoản tự sao chép cột Value của `sessionid` và `csrftoken` vào hai ô che của công cụ trên máy. Không gửi cookie vào chat, không chụp cột Value. Công cụ không đọc profile/cơ sở dữ liệu Chrome, không xuất file cookie; sau xác nhận của chủ tài khoản, gửi phiên bằng public-key encryption tới secret IG_SESSION của đúng repo socialtracking và chạy workflow. User-Agent là tùy chọn. Đây là bước nhập phiên thủ công; đăng nhập Chrome thành công chưa có nghĩa GitHub đã nhận phiên.

### Kết nối Threads

Đăng nhập Threads trong Chrome thường, mở hồ sơ Skyward, rồi chạy `luu-phien-threads.cmd`. Nhập Value của `sessionid` và `csrftoken` thuộc `https://www.threads.com` vào cửa sổ riêng trên máy, tương tự Instagram. Công cụ mã hóa vào secret `THREADS_SESSION` và chạy workflow; không dùng cookie Instagram cho Threads. Bộ đọc lấy query hồ sơ từ trang đăng nhập, đọc tối đa 12 mục và chọn tối đa 5 bài gốc mới nhất của đúng Skyward. Khi chưa có phiên vẫn dùng Threads/Media công khai. Khi phiên bị từ chối, giữ dữ liệu cũ và thử lại sau 3 giờ; thay phiên sẽ thử ngay. Cần kiểm tra một lần chạy với phiên thật để xác nhận kết quả, không đảm bảo luôn đủ 5 bài nếu nền tảng giới hạn dữ liệu.
