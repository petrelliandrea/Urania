; Script di Inno Setup per creare "Installa Urania.exe".
;
; Come si usa:
;   1. Copia sul PC con Inno Setup questa cartella "dist" intera
;      (deve contenere questo file e la sottocartella "Urania").
;   2. Doppio clic su Urania.iss: si apre Inno Setup.
;   3. Menu Build > Compile (oppure F9).
;   4. Accanto a questo file compare "Installa Urania.exe": e' l'installatore.
;
; L'installazione e' per il solo utente che la esegue: non chiede la password
; di amministratore. Gli archivi dell'utente (in %APPDATA%\Urania) non vengono
; toccati ne' dall'installazione ne' dalla disinstallazione.

#define AppName "Urania"
#define AppVersion "1.0.0"

[Setup]
AppId={{6C0F2B7E-4D1A-4E6B-9C55-2A7B1F3E9D10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=.
OutputBaseFilename=Installa Urania
SetupIconFile=Urania\_internal\urania\data\branding\urania.ico
UninstallDisplayIcon={app}\Urania.exe
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Files]
Source: "Urania\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\Urania"; Filename: "{app}\Urania.exe"
Name: "{userdesktop}\Urania"; Filename: "{app}\Urania.exe"

[Run]
Filename: "{app}\Urania.exe"; Description: "Avvia Urania adesso"; Flags: nowait postinstall skipifsilent
