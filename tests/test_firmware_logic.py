"""Execute selected real .hd functions with mocked LEDs; no ASR SDK/hardware.

Requires clang's wasm32 target, a C++11 sysroot and Node.js. Generated files
are written only to --output-dir (or a dedicated temporary directory).
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


def function(source, name):
    m = re.search(r'(?:void|int|bool)\s+' + name + r'\([^;]*?\)\s*\{', source)
    start = m.start(); end = m.end(); depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def run(args, out):
    root = Path(__file__).parents[1] / 'src/asrpro_firmware/tianwen_block_projects'
    snake = (root/'贪吃蛇.hd').read_text(encoding='utf-8')
    music = (root/'功能三.hd').read_text(encoding='utf-8')
    lamp = (root/'蓝牙点灯.hd').read_text(encoding='utf-8')
    final = (root/'最终版本.hd').read_text(encoding='utf-8')
    # Use the source's delay declarations, not a parallel timing implementation.
    delays = '\n'.join('{' + x + '}' for x in re.findall(r'uint16_t frameDelay\[\].*?;', final))
    assert delays.count('frameDelay') == 3
    pre = r'''
#include <stdint.h>
#include <stddef.h>
extern "C" void *memset(void *p,int v, unsigned long n) {
  unsigned char *q=(unsigned char*)p; for(unsigned long i=0;i<n;i++)q[i]=(unsigned char)v;return p;
}
int snakeX[256],snakeY[256],snakeLength,dx,dy,foodX,foodY,score;
uint32_t gameStarted, startRequested;
bool gameOver;
struct {
  const char *input;
  int available(){return *input!=0;}
  char read(){return *input++;}
} Serial;
// Execute one loop iteration per call, including the real UART and app code.
#define delay(ms) return
#define vTaskDelete(x) ((void)0)
uint32_t pendingDirection = 0;
int rand(){return 12345;}
void showScore(){}
void flashRed(){}
uint32_t snid;
bool music_playing=false;
int shown=0,blanked=0,last_color=0;
using SemaphoreHandle_t=int*;
int handle, takes, gives, rgb;
SemaphoreHandle_t lampMutex=nullptr;
const int portMAX_DELAY=-1, pdTRUE=1;
bool monitor=false, held=false, bad_lock=false, reject=false;
int xSemaphoreTake(SemaphoreHandle_t m, int wait) {
  if(m!=&handle || wait!=portMAX_DELAY || held) bad_lock=true;
  if(reject) return 0;
  ++takes;
  held=true;
  return pdTRUE;
}
void xSemaphoreGive(SemaphoreHandle_t m) {
  if(m!=&handle || !held) bad_lock=true;
  ++gives;
  held=false;
}
void check_lock(){if(monitor && !held)bad_lock=true;}
struct LEDs {
  int seen[256] = {}; bool bad=false;
  void pixel_clear(){} void pixel_show(){check_lock();++shown;} void setBrightness(int){check_lock();}
  void pixel_set_all_color(int r,int g,int b){
    check_lock();
    rgb=(r<<16)|(g<<8)|b;
    last_color = r==g && g==b ? r : -1;
    if(!r&&!g&&!b)++blanked;
  }
  void pixel_set_color(int i,int r,int g,int b) {
    if(i<0 || i>=256){bad=true;return;} ++seen[i];
  }
} ASR_WS2812_2;
'''
    core = '\n'.join(function(snake,n) for n in ('getPixelIndex','isOnSnake','generateFood','drawSnake','resetGame','moveSnake','UART_RX','app'))
    core += '\n'.join(function(music,n) for n in ('ASR_CODE','musicPixelIndex','refreshMusicBars'))
    core += function(lamp,'showLamp') + function(lamp,'applyLampCommands')
    core += function(lamp,'ASR_CODE').replace('ASR_CODE','lampVoice')
    rgb = function(final,'displaycolorfulPattern')
    startup = r'''
#undef vTaskDelete
namespace startup {
using TaskHandle_t = void (*)(void*);
const int pdPASS = 1, SECOND_FUNCTION = 2;
int fail, attempts, stopped, errors, red, shown, leds, baud;
TaskHandle_t first;
SemaphoreHandle_t xSemaphoreCreateMutex(){return fail==3 ? nullptr : &handle;}
void musicTask(void*) {}
void app(void*) {}
void UART_RX(void*) {}
void vol_set(int) {}
void setPinFun(int, int) {}
void vTaskDelete(TaskHandle_t task) {
  if (!task) ++stopped;
  else if (task == first) first = nullptr;
  else ++errors;
}
int xTaskCreate(TaskHandle_t task, const char*, int, void*, int, TaskHandle_t* handle) {
  if (++attempts == fail) return -1;
  if (attempts == 1) first = task;
  if (handle) *handle = task;
  return pdPASS;
}
struct {
  void begin(int n) { baud = n; }
  void println(const char*) { ++errors; }
} Serial;
struct {
  void pixel_init(int count) { leds = count; }
  void setBrightness(int) {}
  void pixel_set_all_color(int, int, int) { red = 0; }
  void pixel_set_color(int i, int r, int g, int b) {
    if (i == 0 && r && !g && !b) ++red;
  }
  void pixel_show() { ++shown; }
} ASR_WS2812_2;
bool check(void (*init)(), int fail_at, int count, int rate) {
  fail = fail_at;
  attempts = stopped = errors = shown = red = leds = baud = 0;
  first = nullptr;
  init();
  if (stopped != 1 || leds != count || baud != rate) return false;
  if (fail_at == 3) return attempts == 0 && errors == 1 && !first && !lampMutex;
  if (rate == 0)
    return attempts == 1 && !errors && shown == fail_at && red == fail_at &&
           first == (fail_at ? nullptr : musicTask);
  return attempts == (fail_at == 1 ? 1 : 2) && errors == (fail_at ? 1 : 0) &&
         first == (fail_at ? nullptr : app);
}
'''
    for program, source in [('bars', music), ('game', snake), ('lamp', lamp)]:
        startup += function(source, 'hardware_init').replace('hardware_init', program) + '\n'
    startup += '}\n'
    tests = r'''
extern "C" int run_tests() {
  // All pixel indices are in range and distinct.
  bool seen[256]={};
  for(int y=0;y<16;y++)for(int x=0;x<16;x++){
    int i=getPixelIndex(x,y); if(i<0||i>=256||seen[i])return 1;seen[i]=true;
  }
  unsigned char image[16][16]={}; displaycolorfulPattern(image,image,image);
  if(ASR_WS2812_2.bad)return 2;
  for(int i=0;i<256;i++)if(ASR_WS2812_2.seen[i]!=1)return 3;
  // Exactly one free cell; full board must terminate without random retries.
  snakeLength=255;
  for(int i=0;i<255;i++){snakeX[i]=i%16;snakeY[i]=i/16;}
  if(!generateFood() || foodX!=15 || foodY!=15)return 4;
  snakeX[255]=15;snakeY[255]=15;snakeLength=256;
  if(generateFood())return 5;
  // Growing to capacity preserves the old tail and ends play.
  snakeLength=255;snakeX[0]=14;snakeY[0]=15;
  for(int i=0;i<254;i++){snakeX[i+1]=i%16;snakeY[i+1]=i/16;}
  dx=1;dy=0;foodX=15;foodY=15;score=0;gameStarted=true;gameOver=false;
  moveSnake();if(snakeLength!=256||gameStarted||!gameOver||score!=1)return 6;
  // Multiple inputs in one tick cannot reverse the last committed direction.
  snakeLength=3;snakeX[0]=4;snakeY[0]=4;snakeX[1]=3;snakeY[1]=4;snakeX[2]=2;snakeY[2]=4;
  dx=1;dy=0;foodX=10;foodY=10;__atomic_store_n(&pendingDirection, 'W', __ATOMIC_SEQ_CST);__atomic_store_n(&pendingDirection, 'A', __ATOMIC_SEQ_CST);
  moveSnake();if(dx!=1||dy!=0||snakeX[0]!=5)return 7;
  for(int y=0;y<16;y++)for(int x=0;x<16;x++)
    if(musicPixelIndex(x,y)!=getPixelIndex(x,y))return 8;
  // Serial callbacks only request a change. The display task owns the LEDs.
  shown=blanked=0;
  for(int i=0;i<256;i++)ASR_WS2812_2.seen[i]=0;
  snid=1;ASR_CODE();if(shown||!music_playing)return 9;
  refreshMusicBars();
  if(shown!=1||blanked||ASR_WS2812_2.bad)return 10;
  for(int i=0;i<256;i++)if(ASR_WS2812_2.seen[i]!=1)return 10;
  snid=2;ASR_CODE();if(shown!=1||music_playing)return 11;
  refreshMusicBars();refreshMusicBars();
  if(shown!=2||blanked!=1)return 11;
  snid=1;ASR_CODE();snid=2;ASR_CODE();refreshMusicBars();
  if(shown!=2||blanked!=1)return 12;
  gameStarted=false; Serial.input="EW"; UART_RX(0); app(0);
  if(!gameStarted||snakeX[0]!=4||snakeY[0]!=3)return 13;
  Serial.input="DE"; UART_RX(0); app(0);
  if(snakeX[0]!=5||snakeY[0]!=3)return 14;
  gameStarted=false; Serial.input="WE"; UART_RX(0); app(0);
  if(snakeX[0]!=5||snakeY[0]!=4)return 15;
  gameStarted=false; Serial.input="EWA"; UART_RX(0); app(0);
  if(snakeX[0]!=5||snakeY[0]!=4)return 16;
  if(!startup::check(startup::bars,0,256,0))return 17;
  if(!startup::check(startup::bars,1,256,0))return 18;
  if(!startup::check(startup::lamp,3,64,9600))return 31;
  monitor=true;
  shown=0;
  snid=1;
  lampVoice();
  applyLampCommands("on",2);
  if(shown || bad_lock || takes)return 32;
  for(int fail=0;fail<=2;fail++) {
    if(!startup::check(startup::game,fail,256,115200))return 19+fail;
    if(!startup::check(startup::lamp,fail,64,9600))return 22+fail;
  }
  shown=blanked=0;
  applyLampCommands("on",2);
  if(shown!=1 || last_color!=255 || blanked)return 25;
  applyLampCommands("off",3);
  if(shown!=2 || last_color!=0 || blanked!=1)return 26;
  applyLampCommands("onoff",5);
  if(shown!=4 || last_color!=0 || blanked!=2)return 27;
  applyLampCommands("offon",5);
  if(shown!=6 || last_color!=255 || blanked!=3)return 28;
  // Invalid bursts must not apply an otherwise valid prefix.
  applyLampCommands("",0);
  applyLampCommands("o",1);
  applyLampCommands("onof",4);
  applyLampCommands("offon\r\n",7);
  applyLampCommands("ON",2);
  applyLampCommands("on\0off",6);
  if(shown!=6 || last_color!=255 || blanked!=3)return 29;
  applyLampCommands("ononoffoff",10);
  if(shown!=10 || last_color!=0 || blanked!=5)return 30;
  if(bad_lock || held || takes!=10 || gives!=10)return 33;
  const int colors[]={0xff0000,0x0000ff,0x00ff00,0};
  for(snid=1;snid<=4;++snid){
    lampVoice();
    if(rgb!=colors[snid-1] || shown!=10+snid || bad_lock || held)return 34;
  }
  reject=true;
  snid=2;
  lampVoice();
  applyLampCommands("on",2);
  if(shown!=14 || takes!=14 || gives!=14 || bad_lock || held)return 35;
  return 0;
}
'''
    out.mkdir(parents=True, exist_ok=True)
    cpp=out/'logic.cpp';wasm=out/'logic.wasm'
    cpp.write_text(pre+core+rgb+'\nvoid check_delays(){'+delays+'}\n'+startup+tests,encoding='utf-8')
    env=os.environ.copy();env['TMP']=env['TEMP']=str(out.resolve())
    subprocess.run([args.clang,'--target=wasm32','-std=c++11','-fno-builtin','-nostdlib','-nostdinc++',
                    '--sysroot='+args.sysroot,
                    '-Wl,--no-entry','-Wl,--export=run_tests',str(cpp),'-o',str(wasm)],check=True,env=env)
    js='WebAssembly.instantiate(require("fs").readFileSync(process.argv[1])).then(x=>{let n=x.instance.exports.run_tests();console.log({cases:35,failedCase:n});process.exitCode=n;})'
    subprocess.run([args.node,'-e',js,str(wasm)],check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--clang',required=True);p.add_argument('--sysroot',required=True);p.add_argument('--node',default='node');p.add_argument('--output-dir')
    a=p.parse_args()
    if a.output_dir:run(a,Path(a.output_dir))
    else:
        with tempfile.TemporaryDirectory(prefix='lighting-basic-tests-') as t:run(a,Path(t))
