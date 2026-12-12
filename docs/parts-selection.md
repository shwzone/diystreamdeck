# 부품 선정 (대체 가능성 기준)

조사일: 2026-12-04. 데이터시트, 제조사 페이지, Espressif 문서, KiCad 공식 풋프린트, LCSC/JLCPCB, 디바이스마트 페이지를 직접 읽어 확인한 값만 수치로 적었다. 읽지 못한 값은 "미확인"으로 표시했다. AliExpress 상품 페이지는 읽지 않았다. 가격은 확인한 한 건만 적었다.

## 1. 선정 기준

1. PCB와 케이스를 만든 뒤 부품이 단종되거나 품절되어도 다른 제조사·판매자의 부품을 그대로 꽂을 수 있어야 한다.
2. 풋프린트, 핀 순서, 외형이 여러 제조사에서 같은 부품을 고른다.
3. 화면은 드라이버 IC가 LovyanGFX, TFT_eSPI, esp_lcd 중 둘 이상에서 지원되고, 모듈 핀 순서가 여러 판매자에서 같은 것을 고른다.
4. 단일 공급원 부품은 PCB에서 이중 풋프린트, 핀 헤더 연결, 넓힌 슬롯으로 대비한다.
5. 부품마다 다른 값(인코더 한 칸당 펄스 수, 화면 픽셀 형식, 보드 LED 핀)은 펌웨어 설정값으로 둔다.

## 2. 부품별 선정

### 2.1 MCU 보드

| 선정 부품 | 대체품 | 호환 근거 (풋프린트·핀·외형) | 확인한 치수 | 출처 |
|---|---|---|---|---|
| ESP32-S3-DevKitC-1-N16R8 (ESP32-S3-WROOM-1, 플래시 16MB, PSRAM 8MB) | Espressif ESP32-S3-DevKitC-1U-N16R8 (외장 안테나), Waveshare ESP32-S3-DEV-KIT-N8R8/N16R8, VCC-GND YD-ESP32-S3 등 "DevKitC-1 호환" 44핀 보드 | 2×22핀, 2.54mm 피치, J1/J3 핀 순서가 공식 문서에 고정되어 있다. 호환 보드는 이 핀 순서를 따른다고 판매 설명에 적는다(호환 보드의 핀 순서와 열 간격은 직접 확인하지 못함) | 공식 v1.1 도면: PCB 62.74 × 25.40mm, 핀 피치 2.54mm, 보드 가장자리에서 핀 열 중심까지 1.27mm. 따라서 핀 열 간격은 22.86mm(계산값). 마지막 핀에서 USB 쪽 보드 끝까지 8.00mm | [사용 설명서 v1.1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html), [치수 도면 PDF](https://dl.espressif.com/dl/schematics/esp_idf/DXF_ESP32-S3-DevKitC-1_V1.1_20220429.pdf), [DXF](https://dl.espressif.com/dl/schematics/esp_idf/DXF_ESP32-S3-DevKitC-1_V1.1_20220429.dxf) |

공식 주문 목록에 N8R8은 없다. 현재 목록은 N32R16V, N16R8, 1U-N16R8이고 N8, N8R2 계열은 EOL로 표시되어 있다. N8R8은 호환 보드(Waveshare 등)에만 있는 구성이다. `parts.md`의 "N8R8 또는 N16R8"은 "N16R8(공식) 또는 호환 보드의 N8R8/N16R8"로 읽는다.

핀 순서 (공식 v1.1):

- J1 (1→22): 3V3, 3V3, RST, 4, 5, 6, 7, 15, 16, 17, 18, 8, 3, 46, 9, 10, 11, 12, 13, 14, 5V, G
- J3 (1→22): G, TX(43), RX(44), 1, 2, 42, 41, 40, 39, 38, 37, 36, 35, 0, 45, 48, 47, 21, 20, 19, G, G

쓰지 않을 핀:

| 핀 | 이유 | 출처 |
|---|---|---|
| GPIO0, 3, 45, 46 | 스트래핑 핀. GPIO0과 46은 부트 모드, 45는 VDD_SPI 전압, 3은 JTAG 신호원을 정한다 | [ESP32-S3 데이터시트 v2.2](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf) 3장, [하드웨어 설계 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) |
| GPIO19, 20 | USB D-, D+. 이 기기의 유일한 통신선이다 | [사용 설명서 v1.1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html) |
| GPIO35, 36, 37 | Octal 플래시/PSRAM 모듈(R8 계열)에서 내부 통신에 쓰여 외부 사용 불가 | 같은 문서, [GPIO API 문서](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/gpio.html) |
| GPIO26~32 | 플래시/PSRAM용. 헤더에 나오지 않는다 | [GPIO API 문서](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/gpio.html) |
| GPIO38, 48 | 보드 RGB LED. v1.0은 GPIO48, v1.1은 GPIO38이다. 호환 보드는 어느 쪽인지 제각각이라 둘 다 비운다 | [사용 설명서 v1.1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html) |
| GPIO47 | 1.8V Octal 모듈에서는 SPICLK_P/N(47, 48)이 1.8V 영역이다. 보드를 바꿔도 안전하도록 비운다 | [하드웨어 설계 가이드](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) |
| GPIO43, 44 | UART0 콘솔. 디버그 로그용으로 남긴다(선택) | 사용 설명서 v1.1 |

쓸 수 있는 핀은 GPIO1, 2, 4~18, 21, 39~42로 22개다. 21개를 쓴다. 핀별 배정은 [design.md](design.md) 4장에 있다. 화면 SPI는 FSPI 기본 핀(CS=10, MOSI=11, SCK=12, MISO=13)에 둔다. 이 배정은 J1 표의 FSPICS0/FSPID/FSPICLK/FSPIQ 표기에 근거한다. GPIO1~14, 17, 18은 전원 인가 때 약 60µs 글리치가 있으나 키 입력과 SPI에는 영향이 없다. 백라이트 PWM 핀은 글리치 목록에 없는 GPIO21 또는 39~42에 둔다.

DevKitC-1 핀 배열이 사실상 표준인가: 공식 보드의 핀 순서는 문서로 고정되어 있고, 호환 보드는 "DevKitC-1 호환"으로 판매된다. 다만 호환 보드의 열 간격(22.86mm인지 25.4mm인지)과 폭은 판매 페이지를 읽지 못해 확인하지 못했다. YD-ESP32-S3는 한 정리 사이트에 63.5 × 28mm로 적혀 있어 공식 보드(25.40mm 폭)보다 넓다. 대비책은 3장에 적는다.

### 2.2 화면

| 선정 부품 | 대체품 | 호환 근거 | 확인한 치수 | 출처 |
|---|---|---|---|---|
| 3.5인치 480×320 SPI 모듈, 14핀 2.54mm 헤더형. 1순위 드라이버 ST7796 계열 (LCDwiki MSP3525: IPS, ST7796U, 터치 없음) | LCDwiki MSP3521 (ILI9488, 터치 없음), MSP3520 (ILI9488, 저항막 터치), MSP3526 (ST7796U, 정전 터치), Elecrow DLS24035B (ILI9488) | 1~9번 핀 순서가 같다: VCC, GND, CS, RESET, DC/RS, SDI(MOSI), SCK, LED, SDO(MISO). 10~14번은 터치/SD용이라 쓰지 않는다. 표시 영역이 같다 | 표시 영역 48.96 × 73.44mm (두 계열 공통). MSP3520/3521 PCB 56.34 × 98mm. MSP3525 모듈 외형 55.5 × 98.0 × 12.98mm(핀 헤더 포함), TFT 외형 55.50 × 84.96 × 2.5mm | [MSP3520/3521](http://www.lcdwiki.com/3.5inch_SPI_Module_ILI9488_SKU:MSP3520), [MSP3525/3526](http://www.lcdwiki.com/3.5inch_IPS_SPI_Module_ST7796), [Elecrow ILI9488](https://www.elecrow.com/3-5-inch-480-320-spi-tft-lcd-module-with-ili9488-driver.html) |

ST7796과 ILI9488 비교 (SPI):

| 항목 | ST7796 | ILI9488 | 출처 |
|---|---|---|---|
| SPI 픽셀 형식 | 16비트 RGB565 가능 (픽셀당 2바이트) | SPI에서는 픽셀당 3바이트로 보내야 한다 | [LovyanGFX Panel_ST7796](https://raw.githubusercontent.com/lovyan03/LovyanGFX/master/src/lgfx/v1/panel/Panel_ST7796.hpp), [Panel_ILI948x](https://raw.githubusercontent.com/lovyan03/LovyanGFX/master/src/lgfx/v1/panel/Panel_ILI948x.hpp), [esp_lcd_ili9488](https://components.espressif.com/components/atanisoft/esp_lcd_ili9488) |
| SPI 쓰기 클록 주기 최소 | 66ns (15.1MHz, 계산값) | 50ns (20MHz, 계산값) | [ST7796S 데이터시트 V1.0](https://www.displayfuture.com/Display/datasheet/controller/ST7796s.pdf) 7.4.3절, [ILI9488 데이터시트](https://focuslcds.com/content/ILI9488.pdf) 17.4.3절 |
| SPI 읽기 클록 주기 최소 | 150ns (6.6MHz, 계산값) | 150ns (6.6MHz, 계산값) | 위와 같다 |
| ID 읽기 (RDID4, D3h) | 00h, 77h, 96h | 00h, 94h, 88h | ST7796S 9.3.17절, ILI9488 5.3.30절 |
| 120×120 아이콘 한 장 | 28,800바이트 | 43,200바이트 (1.5배, 계산값) | 위 근거에서 계산 |
| esp_lcd 드라이버 | `espressif/esp_lcd_st7796` (Espressif 공식, SPI/I80/MIPI) | `atanisoft/esp_lcd_ili9488` (개인 저장소). 16비트 데이터를 드라이버가 18비트로 변환한다 | [esp_lcd_st7796](https://components.espressif.com/components/espressif/esp_lcd_st7796), [esp_lcd_ili9488](https://components.espressif.com/components/atanisoft/esp_lcd_ili9488) |
| LovyanGFX | Panel_ST7796 있음 | Panel_ILI9488 있음 | 위 LovyanGFX 링크 |
| TFT_eSPI | 미확인 | ILI9488 드라이버 파일 있음 | [ILI9488_Defines.h](https://raw.githubusercontent.com/Bodmer/TFT_eSPI/master/TFT_Drivers/ILI9488_Defines.h) |

판단:

- 가장 많은 판매자가 같은 것을 파는 형태는 "빨간 PCB, 14핀 헤더, 56 × 98mm급" 3.5인치 SPI 모듈이다. LCDwiki가 MSP352x로 문서화했고 Elecrow가 같은 치수와 핀 순서로 판다. 이 형태에서 문서로 확인된 드라이버는 ILI9488(MSP3520/3521)과 ST7796U(MSP3525/3526, IPS)다.
- 같은 빨간 PCB에 ST7796S를 올린 3.5인치 모듈(판매명 "3.5 inch SPI ST7796S")은 LCDwiki 문서를 찾지 못했다. LCDwiki가 ST7796S로 문서화한 것은 4.0인치(MSP4020/4021)뿐이다. 
- 펌웨어는 ST7796과 ILI9488을 둘 다 지원하도록 만든다. 차이는 초기화 명령과 픽셀 형식(2바이트/3바이트)뿐이므로 설정값 하나로 고른다. 그러면 화면은 드라이버가 달라도 대체된다.
- MSP3520 계열은 VCC 3.3~5V, 신호 3.3V(TTL)로 적혀 있다. MSP3525 계열은 동작 전압 5.0V에 레벨 변환 회로가 있어 3.3V MCU와 호환된다고 적혀 있다. VCC는 5V 핀에서 공급하면 두 계열 모두 맞는다.
- LED 핀은 high에서 켜진다. PWM으로 밝기를 조절한다. MSP3525의 백라이트 전류는 95mA(LED 6개)다. 두 모듈 모두 LED 핀이 모듈 안의 트랜지스터(MSP3525는 BSS138, MSP3520은 S8050)를 거치므로 이 전류는 GPIO로 흐르지 않는다([MSP3525/3526 회로도](https://www.lcdwiki.com/res/MSP3525_MSP3526/3.5inch_SPI_Module_MSP3525_MSP3526_Schematic.pdf), [MSP3520 회로도](https://www.lcdwiki.com/res/MSP3520/3.5%E5%AF%B8SPI%E6%A8%A1%E5%9D%97%E5%8E%9F%E7%90%86%E5%9B%BE.pdf)). 회로는 [design.md](design.md) 4장 "백라이트"에 있다.

### 2.3 키 스위치

창 14.0mm 기준 창 사이 틀 폭은 18.4 − 14.0 = 4.4mm다. JLCPCB는 가공 슬롯과 구리 사이 0.2mm 이상을 요구한다.

| 선정 부품 | 대체품 | 호환 근거 | 확인한 치수 | 출처 |
|---|---|---|---|---|
| 4.2 × 3.2 × 2.5mm SMD 택트 스위치(4단자). 1순위 ALPS SKRP 시리즈 (SKRPABE010: 1.57N, 행정 0.2mm, 10만 회) | C&K PTS810 시리즈 (JLCPCB C221895: PTS810SJG250SMTRLFS, 4N) | 랜드 패턴이 같다. ALPS 랜드 도면: 패드 바깥 간격 5.2mm, 안쪽 간격 3.1mm, 세로 바깥 2.8mm, 안쪽 1.5mm. 여기서 패드 1.05 × 0.65mm, 중심 (±2.075, ±1.075)가 나온다. KiCad 공식 PTS810 풋프린트의 패드가 정확히 이 값이다 | SKRP 몸체 4.2 × 3.2mm, 단자 포함 길이 4.6mm, 높이 2.5mm(몸체 1.8mm). 작동력 1.0/1.57/2.55/3.0/4.0/5.0N 선택 | [ALPS SKRP 시리즈](https://tech.alpsalpine.com/e/products/category/tact-switch/sub/02/series/skrp/), [SKRPABE010](https://tech.alpsalpine.com/e/products/detail/SKRPABE010/), [KiCad SW_SPST_PTS810](https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/master/Button_Switch_SMD.pretty/SW_SPST_PTS810.kicad_mod), [JLCPCB C221895](https://jlcpcb.com/partdetail/ck-PTS810SJG250SMTRLFS/C221895) |
| (더 좁은 틀용) Omron B3U-1000P | 같은 랜드의 타사 부품은 확인하지 못함 | 2단자. 패드 0.9 × 1.7mm, 중심 간격 3.4mm (KiCad). 데이터시트 랜드: 바깥 4.2mm, 안쪽 2.6mm, 폭 1.7mm | 몸체 3 × 2.5mm, 단자 포함 4mm, 높이 1.6mm(몸체 1.2mm). 작동력 1.5N, 예비 행정 0.15mm, 20만 회 | [Omron B3U 데이터시트](https://omronfs.omron.com/en_US/ecb/products/pdf/en-b3u.pdf), [KiCad SW_SPST_B3U-1000P](https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/master/Button_Switch_SMD.pretty/SW_SPST_B3U-1000P.kicad_mod) |
| (창을 12.6mm 이하로 줄일 때) ALPS SKQG 시리즈 5.2 × 5.2 × 1.5mm | XKB TS-1187A-B-A-B (LCSC C318884, 5.1 × 5.1 × 1.5mm, 1.6N) | KiCad 풋프린트 비교: SKQG 패드 1.8 × 1.1mm, 중심 (±3.1, ±1.85). TS-1187A 패드 1.0 × 0.75mm, 중심 (±3.0, ±1.875). TS-1187A 패드가 SKQG 패드 안에 들어간다. SKQG 랜드로 그리면 둘 다 실장된다 | SKQG: 높이 1.5mm, 행정 0.25mm, 작동력 0.98/1.57/2.55/3.43N | [ALPS SKQG](https://tech.alpsalpine.com/e/products/category/tact-switch/sub/02/series/skqg/), [KiCad SKQG](https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/master/Button_Switch_SMD.pretty/SW_SPST_SKQG_WithStem.kicad_mod), [KiCad TS-1187A](https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/master/Button_Switch_SMD.pretty/SW_Push_1P1T_XKB_TS-1187A.kicad_mod), [LCSC C318884](https://www.lcsc.com/product-detail/C318884.html) |

판단:

- 1순위는 SKRP/PTS810급이다. 두 제조사의 랜드 패턴이 수치까지 같고, 랜드 전체가 5.2 × 2.8mm라 4.4mm 틀에 길이 방향으로 놓으면 양쪽에 0.8mm씩 남는다. 몸체 폭 3.2mm도 0.6mm씩 남는다.
- 높이 2.5mm와 행정 0.2mm는 SKRP와 PTS810이 같은 급이므로 키캡과 가이드 판 치수가 유지된다. PTS810의 행정과 작동력 전체 목록은 데이터시트를 읽지 못해 확인하지 못했다.
- 작동력은 1.57N과 2.55N을 함께 주문해 시제품에서 고른다. 키 하나에 스위치 2개를 쓰면 누르는 힘이 2배가 된다.
- B3U는 가장 작지만 같은 랜드의 타사 부품을 확인하지 못했다. 예비안으로만 둔다.
- 6×6mm급과 3×6mm급 범용 스위치는 제조사 공통 랜드를 문서로 확인하지 못해 선정하지 않았다.

### 2.4 로터리 인코더

| 선정 부품 | 대체품 | 호환 근거 | 확인한 치수 | 출처 |
|---|---|---|---|---|
| EC11 수직형, 누름 스위치 포함, 6mm D컷(플랫) 축 20mm. 기준 풋프린트는 ALPS EC11E (예: EC11E15244G1, 30칸/15펄스, 스위치 행정 0.5mm) | Bourns PEC11R-4xxxF-Sxxxx (예: PEC11R-4020F-S0024), 범용 EC11 호환품 | 신호 핀 5개 배치가 같다. ALPS: A-C-B 2.5mm 간격(A–B 5mm), 스위치 D–E 5mm, 두 줄 사이 7.5 + 7 = 14.5mm, 구멍 5-ø1. Bourns: A-C-B 폭 5.0mm, 스위치 핀 5.0mm, 7.5 + 7.0mm, ø1.0 5개. 고정 러그만 다르다(아래) | ALPS: 몸체 폭 11.7mm, 축 ø6, 플랫 두께 4.5mm, 축 길이 20mm. Bourns: 몸체 12.5 × 13.4mm, 축 ø6.0 ± 0.1, 플랫 두께 4.5mm, 부싱 M7 × 0.75, 축 길이 15/20/25/30mm | [ALPS EC11E 카탈로그](https://tech.alpsalpine.com/cms.media/product_catalog_ec_01_ec11e_en_611f078659.pdf), [EC11E15244G1](https://tech.alpsalpine.com/e/products/detail/EC11E15244G1/), [Bourns PEC11R 데이터시트](https://www.bourns.com/docs/Product-Datasheets/PEC11R.pdf) |

러그 차이:

| 항목 | ALPS EC11E | Bourns PEC11R-4xxxF-S |
|---|---|---|
| 러그 간격 | 12.5 ± 0.05mm | 13.2mm |
| 러그 구멍 | 1.5 × 2.6mm | 1.8 × 2.6mm |

러그 간격이 0.7mm 다르다. PCB에서 슬롯을 넓혀 둘 다 받는다(3장).

칸과 펄스:

| 부품 | 칸(detent) / 펄스 | 출처 |
|---|---|---|
| ALPS EC11E | 18/9, 30/15, 36/18 | ALPS 카탈로그 |
| Bourns PEC11R | 18칸/18펄스, 24칸/24 또는 12펄스, 12칸/12 또는 24펄스, 칸 없음 | Bourns 데이터시트 |
| 범용 EC11 | 20칸/20펄스로 판매되는 것이 흔하다(판매 설명 기준) | [Handsontec](https://handsontec.com/index.php/product/ec11-rotary-encoder-with-push-button-switch/) (검색 결과 요약으로만 확인) |

한 칸당 펄스 수가 부품마다 다르다(ALPS는 한 칸에 반 주기, Bourns 24/24는 한 칸에 한 주기). 펌웨어 `encoder` 모듈에 "한 칸당 A 에지 수"(`DECK_ENCODER_A_EDGES_PER_DETENT`, 1 또는 2) 설정을 둔다.

쉬는 자리의 신호: ALPS는 제품에 따라 쉬는 자리에서 A, B를 모두 보장하거나 A만 보장한다고 적는다. EC11E15244G1의 출력 파형 그림에서는 쉬는 자리가 A 신호의 OFF 구간과 ON 구간 가운데에 있고, B의 에지는 쉬는 자리 가까이에 있다. 그래서 펌웨어는 A가 바뀌는 순간에만 B를 읽어 방향을 정하고, 쉬는 자리에서의 B 값은 쓰지 않는다. 그림을 눈으로 읽은 것이므로 회전 방향과 함께 실물로 확인한다.

떨림: EC11E15244G1은 R = 5kΩ에서 채터링 최대 3ms, 바운스 최대 2ms다.

출처: [EC11E15244G1 제품 페이지](https://tech.alpsalpine.com/e/products/detail/EC11E15244G1/)의 Output Wave, Sliding Noise, Cautions 항목.

그 밖의 값:

- 누름 스위치: ALPS 행정 0.5 ± 0.3mm, 작동력 6N(+2.5, −2). Bourns 행정 0.5 ± 0.3mm, 작동력 610 ± 306gf. 같은 급이다.
- 수명: ALPS 회전 15,000회, 스위치 20,000회. Bourns 회전 30,000회, 스위치 20,000회.
- 손잡이: 두 제조사 모두 ø6, 플랫 두께 4.5mm다. 6mm D컷용 손잡이가 양쪽에 맞는다. 톱니(knurled) 축은 Bourns에 K 옵션(ø6, 18톱니)이 있으나 ALPS 카탈로그 목록은 전부 플랫이다. D컷으로 고정한다.
- 필터: Bourns 권장 회로는 A, B 각각 10kΩ 풀업, 10kΩ 직렬, 0.01µF다. `parts.md`의 100nF는 10nF로 바꾸거나 두 값 모두 실장 가능한 0603 자리를 둔다.
- 국내 구매: 디바이스마트에 PEC11R-4020K-S0024가 Digi-Key 구매 대행 상품으로 있다(조회 시 구매 가능 814개, 준비 4~5일, 4,870원 VAT 별도). 이 품번은 톱니 축(K)이다. D컷은 품번 가운데가 F인 것을 고른다.

출처: [디바이스마트 PEC11R-4020K-S0024](https://www.devicemart.co.kr/goods/view?no=6972451)

### 2.5 커넥터와 소자

| 선정 부품 | 대체품 | 호환 근거 | 확인한 치수 | 출처 |
|---|---|---|---|---|
| 2.54mm 1×22 핀 소켓 2개 (MCU 보드용) | 1×40 소켓을 잘라 쓰는 것, 제조사 무관 | 2.54mm 피치 범용 규격. 공식 보드가 2×22핀, 2.54mm다 | 피치 2.54mm, 열 간격 22.86mm(계산값) | [DevKitC-1 치수 도면](https://dl.espressif.com/dl/schematics/esp_idf/DXF_ESP32-S3-DevKitC-1_V1.1_20220429.pdf) |
| 2.54mm 1×14 핀 소켓 또는 1×9 (화면용) | 2.54mm 점퍼 케이블 | 모듈 헤더가 14P 2.54mm다. 1~9번만 쓴다 | 14P, 2.54mm | [LCDwiki MSP3525](http://www.lcdwiki.com/3.5inch_IPS_SPI_Module_ST7796) |
| 10kΩ 저항 8개 (인코더 풀업 4, 직렬 4) | 0603 범용 | 규격품 | — | [Bourns PEC11R](https://www.bourns.com/docs/Product-Datasheets/PEC11R.pdf) |
| 10nF 커패시터 4개 (인코더 A, B) | 0603 X7R 범용. 100nF로 바꿔 실장 가능 | 규격품 | — | 같은 문서 |
| 100nF 커패시터 (화면 VCC 근처 1개) | 0603 범용 | 규격품 | — | 일반 설계 관행. 출처 없음 |

키 입력은 내부 풀업을 쓰므로 외부 소자가 없다. 소켓 높이는 제품마다 달라 확인하지 못했다. 케이스 높이를 정하기 전에 실물로 잰다.

### 2.6 PCB 제작 (JLCPCB 기준)

| 항목 | 확인한 내용 | 출처 |
|---|---|---|
| 솔더마스크 | 검은색 선택 가능. 검은색과 흰색은 최소 패드 간격이 0.13mm(다른 색 0.10mm) | [JLCPCB 제작 사양](https://jlcpcb.com/capabilities/pcb-capabilities) |
| 창(비도금 가공) | 최소 슬롯 폭 1.0mm, CNC 가공, 공차 ±0.2mm. 모서리가 둥글지 않은 사각 구멍은 지원하지 않는다 | 같은 페이지 |
| 구리와 가공면 거리 | 가공 슬롯과 외곽에서 0.2mm 이상 | 같은 페이지 |
| 외곽 공차 | ±0.2mm(일반), ±0.1mm(정밀) | 같은 페이지 |
| 도금 슬롯 | 최소 폭 0.5mm(2층), 길이는 폭의 2배 이상. 인코더 러그 슬롯에 해당 | 같은 페이지 |

설계 메모:

- 창 모서리에 반지름을 준다. 최소 반지름은 페이지에 없어 확인하지 못했다. 1mm 이상으로 그린다.
- 창 공차가 ±0.2mm이므로 창과 키캡 사이 틈은 0.3mm 이상으로 잡는다.
- 무광 검정 옵션이 있는지는 확인하지 못했다.

## 3. 대체 불가 위험이 남는 부품과 PCB 설계 대비책

| 위험 | 내용 | 대비책 |
|---|---|---|
| 화면 모듈 (가장 큼) | 모듈 PCB에서 표시 영역이 놓인 위치와 고정 구멍 위치를 문서로 확인하지 못했다. 판매자마다 PCB 폭이 56.34mm와 55.5mm로 다르다. 틀 PCB의 창 8개는 표시 영역에 맞춰야 하므로, 모듈이 바뀌면 창이 어긋날 수 있다 | (1) 틀 PCB를 모듈의 고정 구멍에 직접 체결하지 않는다. 3D 출력 받침이 LCD 유리 외곽(TFT 외형 55.50 × 84.96mm)을 기준으로 모듈을 잡게 한다. 모듈이 바뀌면 받침만 다시 출력한다. (2) 연결은 FPC가 아니라 14핀 2.54mm 헤더로 한다. (3) 주문할 때 모듈을 2~3개 산다. (4) 창을 표시 칸(18.4mm)보다 작게(14mm) 내면 ±1mm 정도의 위치 차이는 펌웨어에서 아이콘 위치를 옮겨 흡수한다. 화면 오프셋(x, y)을 설정값으로 둔다 |
| 화면 드라이버 | 같은 외형에 ILI9488과 ST7796이 섞여 팔린다. 주문한 것과 다른 드라이버가 올 수 있다 | 펌웨어가 두 드라이버를 모두 지원하고 설정으로 고른다. PC가 보내는 아이콘은 RGB565로 고정하고, ILI9488일 때 기기에서 3바이트로 바꿔 보낸다 |
| MCU 보드 열 간격 | 공식 보드는 열 간격 22.86mm다. 호환 보드 가운데 폭이 28mm급인 것이 있고 열 간격은 확인하지 못했다 | 한쪽 소켓 열을 2줄(2.54mm 간격)로 그린다. 22.86mm와 25.40mm의 차이가 정확히 2.54mm이므로 두 간격을 모두 받는다. 두 줄의 같은 번호 핀은 서로 연결한다 |
| MCU 보드 USB 위치, 길이 | 호환 보드는 USB 커넥터 종류와 보드 길이가 다르다(공식 62.74mm, YD 63.5mm로 적힌 자료 있음) | USB 구멍은 케이스(3D 출력)에만 두고 PCB에는 의존하지 않는다. 케이스의 USB 구멍을 폭넓게 낸다 |
| MCU 보드 LED 핀 | RGB LED가 v1.0은 GPIO48, v1.1은 GPIO38이다 | GPIO38, 47, 48을 PCB에서 쓰지 않는다 |
| 인코더 러그 | ALPS 12.5mm(구멍 1.5 × 2.6), Bourns 13.2mm(구멍 1.8 × 2.6) | 러그 슬롯을 두 값을 모두 덮게 넓힌다. 두 수치가 중심 간격이라면 축 중심에서 5.5~7.5mm 구간을 덮는 약 2.2 × 2.8mm 슬롯(중심 간격 13.0mm)이 된다(계산값). 주문 전에 실물 또는 3D CAD로 확인한다. 신호 핀 5개는 그대로 호환된다 |
| 인코더 펄스 수 | 부품마다 한 칸당 펄스가 다르다 | 펌웨어 설정값 |
| 택트 스위치 | SKRP/PTS810은 랜드가 같아 위험이 낮다. 범용 "3×4mm" 스위치가 같은 랜드인지는 확인하지 못했다 | SKRP 랜드(패드 1.05 × 0.65mm)를 길이 방향 바깥으로 0.3mm쯤 늘려 그리면 단자 길이 차이를 흡수한다. 여유분을 30개 이상 주문한다 |
| B3U | 같은 랜드의 타사 부품 미확인. 사실상 단일 공급원 | 선정하지 않는다. 쓰게 되면 B3U와 SKRP 랜드를 겹쳐 그리는 이중 풋프린트로 한다 |

## 4. 확인하지 못한 것

- 화면 모듈 PCB에서 표시 영역의 위치, 고정 구멍의 지름과 간격. LCDwiki 페이지 본문에 수치가 없고 도면 이미지는 읽지 못했다.
- 화면 모듈의 핀 헤더가 납땜된 방향(앞/뒤)과 위치. 틀 PCB가 화면 위에 올라가는 구조에서 모듈 헤더를 어떻게 틀 PCB나 MCU 보드로 잇는지는 실물을 보고 정해야 한다.
- 빨간 PCB의 3.5인치 ST7796S(비 IPS) SPI 모듈의 공식 문서. LCDwiki에서 찾지 못했다.
- ILI9488이 4선 SPI에서 RGB565를 받는지. 데이터시트 4.7.2절은 65K 색(DBI 101)을 지원 형식으로 적는다. 반면 [TFT_eSPI](https://raw.githubusercontent.com/Bodmer/TFT_eSPI/master/TFT_Drivers/ILI9488_Init.h)는 SPI에서 3Ah에 66h(18비트)를 쓰고, [esp_lcd_ili9488 소스](https://raw.githubusercontent.com/atanisoft/esp_lcd_ili9488/main/esp_lcd_ili9488.c)에는 SPI에서 16비트가 동작하지 않는다는 주석이 있다. 칩 제조사의 설명은 찾지 못했다. 픽셀당 3바이트를 기준으로 한다.
- TFT_eSPI의 ST7796 지원 여부. 파일을 읽지 않았다.
- 호환 MCU 보드(Waveshare, YD-ESP32-S3 등)의 열 간격과 폭. YD-ESP32-S3의 63.5 × 28mm는 제3자 정리 사이트 값이다. 핀 순서는 YD-ESP32-S3만 공식 보드와 같음을 확인했다([YD-ESP32-S3 README](https://raw.githubusercontent.com/vcc-gnd/YD-ESP32-S3/main/README.md), RGB LED는 GPIO48). Waveshare는 순서가 그림으로만 있어 대조하지 못했다.
- 공식 DevKitC-1의 USB 커넥터 종류와 부품 포함 높이.
- C&K PTS810 데이터시트 원문(작동력 목록, 행정, 수명). Littelfuse 403, Farnell·Arrow 응답 없음. 랜드 패턴은 KiCad 공식 풋프린트로 확인했다.
- XKB TS-1187A 데이터시트 원문. LCSC 상품 페이지와 KiCad 풋프린트로만 확인했다.
- 3×4mm, 3×6mm, 6×6mm급 범용(HRO, XKB 등) 택트 스위치의 공통 랜드와 품번. Omron B3FS도 확인하지 않았다.
- Bourns 러그 간격 13.2mm가 중심 간격인지 여부. 도면에서 그렇게 읽히지만 단정하지 못한다.
- KiCad 공식 EC11E 풋프린트는 러그를 중심에서 ±5.6mm(간격 11.2mm)에 두고 있어 ALPS 카탈로그의 12.5mm와 다르다. 어느 쪽이 실물과 맞는지 확인하지 못했다. KiCad 풋프린트를 그대로 쓰지 말고 실물로 맞춘다.
- 범용 EC11 호환품의 풋프린트와 칸/펄스 수. 데이터시트를 찾지 못했다.
- 국내 쇼핑몰 재고. 디바이스마트, 엘레파츠, IC뱅큐의 검색 결과 페이지는 읽히지 않았다. 디바이스마트의 PEC11R 상품 한 건만 확인했다. ESP32-S3 보드, 화면 모듈, 택트 스위치의 국내 판매 여부와 가격은 확인하지 못했다.
- AliExpress 상품 페이지는 열지 않았다.
- JLCPCB의 내부 모서리 최소 반지름과 무광 검정 옵션.
- 핀 소켓의 높이.
