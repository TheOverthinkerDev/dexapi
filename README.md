# dexapi

Một file Python, không cần thư viện ngoài, đọc trực tiếp file DEX trong APK/JAR để tìm **lệch API giữa app và thư viện** trên ROM port. Đây là loại lỗi gây `NoSuchMethodError` hoặc `AbstractMethodError` khi một app hệ thống được cập nhật mà thư viện nó dùng thì không, hoặc ngược lại.

*Zero-dependency DEX reader that finds methods an app calls on a shared library that the library does not define (NoSuchMethodError on ROM ports), and diffs the public API of two library builds.*

## Dùng

```sh
# Mọi method mà APP gọi trên class thuộc PREFIX nhưng APP không tự định nghĩa
# (tức phải lấy từ LIB lúc chạy) và LIB lại không có:
python -I dexapi.py check LIB.apk APP.apk [APP2.apk ...] [--prefix Lcom/xiaomi/continuity/]

# API có trong NEW mà OLD không có (và class bị bỏ):
python -I dexapi.py diff OLD.apk NEW.apk [--prefix Lcom/xiaomi/continuity/]
```

Ví dụ thật: TeleService của HyperOS 4 với LyraSdkSpp 5.0.136 của một ROM port:

```
== com.android.phone.apk: bundles 0 Lcom/xiaomi/continuity/ classes, 66 refs to library
   MISSING METHOD Lcom/xiaomi/continuity/networking/TrustedDeviceInfo;->hasRemote()Z
```

Đó chính là lỗi khiến `com.android.phone` crash liên tục. Bản sửa: [lyra-hasremote-fix](https://github.com/TheOverthinkerDev/lyra-hasremote-fix).

## Giới hạn

- Chỉ đi theo chuỗi lớp cha và interface **bên trong LIB**. Method kế thừa từ framework (ví dụ `Enum.ordinal()`, `Object.hashCode()`) có thể bị báo thiếu nhầm, nên cần lọc tay.
- Không xét `invoke-polymorphic`, reflection hay nạp class động.
- `check` chỉ xem class mà APP **không** tự đóng gói. Nếu APP có bản SDK riêng thì nó không phụ thuộc vào LIB.
