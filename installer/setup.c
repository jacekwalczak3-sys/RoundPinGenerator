/* MIT - Round Pin Generator PRO Windows per-user installer. No CRT. */
typedef unsigned short W;
typedef unsigned int U;
typedef unsigned long long Q;
typedef int I;
typedef void *H;
#define NULL ((void*)0)
#define BAD ((H)-1)
#define CAP 512
#define WIDE(x) ((const W*)L##x)
#define A(n,type) ((type)iat[n])
/* Import slots: terminate each DLL's group with a zero. */
volatile Q iat[27] __attribute__((section(".data"))) = {0};
#define Env A(0,U(*)(const W*,W*,U))
#define Attr A(1,U(*)(const W*))
#define Mkdir A(2,I(*)(const W*,H))
#define Create A(3,H(*)(const W*,U,U,H,U,U,H))
#define Write A(4,I(*)(H,const void*,U,U*,H))
#define Close A(5,I(*)(H))
#define Move A(6,I(*)(const W*,const W*))
#define Del A(7,I(*)(const W*))
#define Rmdir A(8,I(*)(const W*))
#define Time A(9,void(*)(void*))
#define Module A(10,U(*)(H,W*,U))
#define Copy A(11,I(*)(const W*,const W*,I))
#define Cmd A(12,W*(*)(void))
#define Lang A(13,W(*)(void))
#define Exit A(14,void(*)(U))
#define Snapshot A(15,H(*)(U,U))
#define First A(16,I(*)(H,void*))
#define Next A(17,I(*)(H,void*))
#define PID A(18,U(*)(void))
#define Msg A(20,I(*)(H,const W*,const W*,U))
#define RegCreate A(22,I(*)(H,const W*,U,W*,U,U,H,H*,U*))
#define RegSet A(23,I(*)(H,const W*,U,U,const void*,U))
#define RegClose A(24,I(*)(H))
#define RegDelete A(25,I(*)(H,const W*))
#define HKCU ((H)(long long)(int)0x80000001)
static const W regkey[]=L"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\RoundPinGeneratorPRO";
static const W product[]=L"Round Pin Generator PRO 3.2.0";
static W app[CAP], fusion[CAP], addins[CAP], target[CAP], backups[CAP], stage[CAP], saved[CAP], exe[CAP], installedexe[CAP], path[CAP], command[CAP], message[2048];
static int pl;
static const W *tr(const W *p,const W *e){return pl?p:e;}
static U len(const W*s){U n=0;while(s[n])n++;return n;}
static W lower(W c){return c>=L'A'&&c<=L'Z'?c+32:c;}
static int ieq(const W*a,const W*b){while(*a&&lower(*a)==lower(*b)){a++;b++;}return lower(*a)==lower(*b);}
static int starts(const W*a,const W*b){while(*b){if(*a++!=*b++)return 0;}return 1;}
static int contains(const W*a,const W*b){for(;*a;a++)if(starts(a,b))return 1;return 0;}
static int cat(W*d,U cap,const W*s){U a=len(d),b=len(s);if(a+b>=cap)return 0;for(U i=0;i<=b;i++)d[a+i]=s[i];return 1;}
static int set(W*d,U cap,const W*s){d[0]=0;return cat(d,cap,s);}
static int join(W*d,const W*a,const W*b){return set(d,CAP,a)&&cat(d,CAP,L"\\")&&cat(d,CAP,b);}
static int dir(const W*s){U a=Attr(s);return a!=0xffffffff&&(a&16)&&!(a&1024);}
static int exists(const W*s){return Attr(s)!=0xffffffff;}
static int make(const W*s){return dir(s)||(!exists(s)&&Mkdir(s,NULL));}
static void tell(const W*s,U flags){Msg(NULL,s,product,flags);}
static int ask(const W*s){return Msg(NULL,s,product,0x24)==6;}
static void fail(const W*s){tell(s,0x10);Exit(1);}
static void digits(W*d,U n,U count){W b[12];b[count]=0;while(count){b[--count]=(W)(L'0'+n%10);n/=10;}cat(d,CAP,b);}
static int unique(W*d,const W*prefix){
 W t[8];Time(t);
 W name[CAP];set(name,CAP,prefix);
 digits(name,t[0],4);digits(name,t[1],2);digits(name,t[3],2);
 cat(name,CAP,L"-");digits(name,t[4],2);digits(name,t[5],2);digits(name,t[6],2);cat(name,CAP,L"-");digits(name,PID(),10);
 for(U i=0;i<100;i++){if(!join(d,backups,name))return 0;if(i){cat(d,CAP,L"-");digits(d,i,2);}if(!exists(d))return 1;}return 0;
}
struct proc { U size,usage,pid; Q heap; U mod,threads,parent; I priority; U flags; W name[260]; };
static struct proc proc;
static int fusion_running(void){
 H h=Snapshot(2,0);if(h==BAD)return -1;
 proc.size=sizeof(proc);int r=0;
 if(!First(h,&proc)){Close(h);return -1;}
 do {if(ieq(proc.name,L"Fusion360.exe")||ieq(proc.name,L"Fusion.exe")||ieq(proc.name,L"AutodeskFusion.exe")){r=1;break;}}while(Next(h,&proc));
 Close(h);return r;
}
/* Generated at build time from the official ZIP; paths are fixed and validated. */
#include "payload.h"
static int stage_created;
static int write_payload(void){
 if(!Mkdir(stage,NULL))return 0;
 stage_created=1;
 if(!join(path,stage,L"icons")||!Mkdir(path,NULL))return 0;
 for(U i=0;i<file_count;i++){
  if(!join(path,stage,files[i].name))return 0;
  H h=Create(path,0x40000000,0,NULL,1,0x80,NULL);
  if(h==BAD)return 0;
  U written=0;I ok=Write(h,payload+files[i].offset,files[i].size,&written,NULL);Close(h);
  if(!ok||written!=files[i].size)return 0;
 }
 return 1;
}
static void clear_stage(void){
 if(!stage_created)return;
 for(U i=0;i<file_count;i++)if(join(path,stage,files[i].name))Del(path);
 if(join(path,stage,L"icons"))Rmdir(path);
 Rmdir(stage);
}
static I regstr(H h,const W*n,const W*v){return RegSet(h,n,0,1,v,(len(v)+1)*2)==0;}
static int register_uninstall(void){
 U n=Module(NULL,exe,CAP);if(!n||n>=CAP)return 0;
 if(!join(installedexe,backups,L"RoundPinGenerator_PRO_Setup.exe"))return 0;
 if(!ieq(exe,installedexe)&&!Copy(exe,installedexe,0))return 0;
 if(!set(command,CAP,L"\"")||!cat(command,CAP,installedexe)||!cat(command,CAP,L"\" --uninstall"))return 0;
 H k=NULL;U disp=0,one=1;
 if(RegCreate(HKCU,regkey,0,NULL,0,2,NULL,&k,&disp))return 0;
 int ok=regstr(k,L"DisplayName",product)&&regstr(k,L"DisplayVersion",L"3.2.0")&&regstr(k,L"Publisher",L"Round Pin Generator")&&regstr(k,L"UninstallString",command)&&regstr(k,L"InstallLocation",target)&&!RegSet(k,L"NoModify",0,4,&one,4)&&!RegSet(k,L"NoRepair",0,4,&one,4);
 RegClose(k);return ok;
}
void entry(void){
 pl=(Lang()&0x3ff)==0x15;
 U n=Env(L"APPDATA",app,CAP);
 if(!n||n>=CAP||!join(fusion,app,L"Autodesk\\Autodesk Fusion 360")||!join(addins,fusion,L"API\\AddIns")||!join(target,addins,L"RoundPinGenerator_PRO")||!join(backups,app,L"RoundPinGenerator_PRO_Backups"))fail(tr(L"Nie można ustalić katalogu AppData.",L"Cannot locate AppData."));
 int uninstall=contains(Cmd(),L" --uninstall");
 if(!uninstall&&!dir(fusion))fail(tr(L"Nie znaleziono standardowego katalogu Autodesk Fusion. Uruchom Fusion przynajmniej raz, zamknij je i spróbuj ponownie.",L"Standard Autodesk Fusion folder not found. Run Fusion once, close it and try again."));
 if(fusion_running()!=0)fail(tr(L"Zamknij Autodesk Fusion przed instalacją lub odinstalowaniem i spróbuj ponownie.",L"Close Autodesk Fusion before installing or uninstalling, then try again."));
 if(exists(target)&&!dir(target))fail(tr(L"Katalog wtyczki nie jest zwykłym folderem. Instalacja została przerwana.",L"The add-in path is not a regular folder. Setup stopped."));
 if(uninstall){
  if(!ask(tr(L"Odinstalować Round Pin Generator PRO? Kopia wtyczki pozostanie w AppData.",L"Uninstall Round Pin Generator PRO? A backup will remain in AppData.")))Exit(0);
  if(exists(target)&&(!make(backups)||!unique(saved,L"uninstalled-")||!Move(target,saved)))fail(tr(L"Nie udało się przenieść wtyczki. Nie zmieniono instalacji.",L"Could not move the add-in. Installation was not changed."));
  I result=RegDelete(HKCU,regkey);if(result&&result!=2)tell(tr(L"Wtyczka usunięta z Fusion, ale nie udało się usunąć wpisu z listy aplikacji.",L"Add-in removed from Fusion, but the Apps entry could not be removed."),0x30);
  else {tell(tr(L"Wtyczka odinstalowana. Kopie zapasowe zachowano.",L"Add-in uninstalled. Backups retained."),0x40);}
  Exit(0);
 }
 set(message,2048,tr(L"Zainstalować Round Pin Generator PRO 3.2.0 w katalogu:\n",L"Install Round Pin Generator PRO 3.2.0 into:\n"));
 cat(message,2048,target);cat(message,2048,tr(L"\n\nJeśli istnieje poprzednia wersja PRO, zostanie przeniesiona do kopii zapasowej.",L"\n\nAny existing PRO version will be moved to a backup."));
 if(!ask(message))Exit(0);
 if(!join(path,fusion,L"API")||!make(path)||!make(addins)||!make(backups)||!unique(stage,L"stage-"))fail(tr(L"Nie można przygotować katalogu instalacji.",L"Could not prepare installation directories."));
 if(!write_payload()){clear_stage();fail(tr(L"Nie udało się zapisać plików. Poprzednia wersja nie została zmieniona.",L"Could not write files. The previous version was not changed."));}
 int had=exists(target);
 if(had&&(!unique(saved,L"backup-")||!Move(target,saved))){clear_stage();fail(tr(L"Nie udało się utworzyć kopii zapasowej. Poprzednia wersja pozostała w katalogu dodatków.",L"Backup failed. Previous version remains in the add-ins folder."));}
 if(!Move(stage,target)){
  int restored=!had||Move(saved,target);clear_stage();
  if(!restored)fail(tr(L"Instalacja nie powiodła się. Poprzednia wersja jest w folderze RoundPinGenerator_PRO_Backups w AppData.",L"Install failed. Previous version is in RoundPinGenerator_PRO_Backups in AppData."));
  fail(tr(L"Instalacja nie powiodła się. Przywrócono poprzedni stan.",L"Install failed. Previous state restored."));
 }
 int reg=register_uninstall();
 set(message,2048,tr(L"Zainstalowano PRO 3.2.0.\n\n1. Uruchom Autodesk Fusion.\n2. Naciśnij Shift+S (Skrypty i dodatki).\n3. Wybierz RoundPinGenerator_PRO, włącz Uruchom i Uruchom przy starcie.",L"PRO 3.2.0 installed.\n\n1. Start Autodesk Fusion.\n2. Press Shift+S (Scripts and Add-Ins).\n3. Select RoundPinGenerator_PRO, run it and enable Run on Startup."));
 if(!reg)cat(message,2048,tr(L"\n\nNie udało się dodać wpisu do listy aplikacji. Odinstalowanie: usuń folder RoundPinGenerator_PRO z AddIns po zamknięciu Fusion.",L"\n\nCould not register in Apps. To uninstall, close Fusion and remove its RoundPinGenerator_PRO folder from AddIns."));
 tell(message,reg?0x40:0x30);Exit(0);
}
