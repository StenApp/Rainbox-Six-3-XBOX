# Xbox Rainbow Six 3 — RSM / UE2 Package Format
## Vollständige Formatdokumentation
### Quelle: Reverse Engineering von default.xbe (RS3 Xbox, Build 5659)

---

## Übersicht

RS3 Xbox verwendet **Unreal Engine 2** mit Licensee-Modifikationen von Red Storm Entertainment.
Alle Packages (RSM, UTX, USX/USM, UKX, UAX) teilen denselben Header.

- **Magic:** `0x9E2A83C1`
- **FileVersion:** `0x0076` (118)
- **LicenseeVersion:** `0x0015` (21) Xbox / `0x000D` (13) PC

---

## 1. Datei-Stream-Reihenfolge (Xbox, Licensee = 0x15)

```
[Xbox-Extra]  4 Bytes  DWORD  — Xbox-only, wird verworfen, Bedeutung unbekannt
[Header]     ~60 Bytes        — Standard UE2 + Erweiterungen
[NameTable]  variabel         — Array von FNameEntry
[ImportTable] variabel        — Array von FObjectImport
[ExportTable] variabel        — Array von FObjectExport
[ExportData]  variabel        — Serialisierte Objekte (Texturen, Meshes, ...)
[Generations] variabel        — Heritage/Generations-Tabelle
```

> ⚠️ Das **Xbox-Extra-DWORD** steht ganz am Anfang der Datei, VOR dem Magic.
> PC-Loader erwartet Magic als erstes Byte → Offset-Shift von 4 Bytes.

---

## 2. Package Header

Nach dem Xbox-Extra-DWORD folgt der eigentliche Header.
**Alle Werte Little-Endian.**

```
Offset   Size  Typ    Feld               Beschreibung
------   ----  ---    ----               -----------
+0x00       4  DWORD  Magic              immer 0x9E2A83C1
+0x04       2  WORD   FileVersion        0x0076 (118) bei RS3
+0x06       2  WORD   LicenseeVersion    0x0015 Xbox / 0x000D PC
+0x08       4  DWORD  PackageFlags       Flags (siehe unten)
+0x0C       4  INT    NameCount          Anzahl Einträge in der NameTable
+0x10       4  INT    NameOffset         Datei-Offset zur NameTable
+0x14       4  INT    ExportCount        Anzahl Objekte im ExportTable
+0x18       4  INT    ExportOffset       Datei-Offset zum ExportTable
+0x1C       4  INT    ImportCount        Anzahl Einträge im ImportTable
+0x20       4  INT    ImportOffset       Datei-Offset zum ImportTable
```

**Nur wenn FileVersion >= 0x44 (68) — gilt für alle RS3-Packages (v118):**

```
+0x24       4  INT    HeritageCount      Anzahl Generations-Einträge
+0x28       4  INT    HeritageOffset     Datei-Offset zur Generations-Tabelle
+0x2C      16  GUID   PackageGuid        Package-GUID (4x DWORD = 16 Bytes)
+0x3C       4  INT    GenerationCount    Anzahl Generations im nachfolgenden Array
+0x40    8*N  Array  Generations[N]     N = GenerationCount, je 8 Bytes:
                       +0x00  4  INT  ExportCount_Gen
                       +0x04  4  INT  NameCount_Gen
```

**Header-Ende = 0x40 + GenerationCount × 8**

Typisch für RS3: GenerationCount = 1, also Header-Ende bei 0x48.

### PackageFlags Bitmask

```
0x00000001  PKG_AllowDownload     Darf per Netzwerk übertragen werden
0x00000002  PKG_ClientOptional    Client braucht es nicht zwingend
0x00000004  PKG_ServerSideOnly    Nur Server-seitig relevant
0x00000008  PKG_BrokenLinks       Gebrochene Import-Verweise
0x00000010  PKG_Insecure          Nicht signiert
0x00000020  PKG_Official          Offizielles Ubisoft/Red-Storm-Package
0x00008000  PKG_Cooked            Xbox: kompiliert/gecookt (häufig gesetzt)
```

---

## 3. Name Table (NameOffset)

Direkt lesbare String-Tabelle. Jeder Eintrag = **FNameEntry**:

```
Offset  Size   Typ     Feld        Beschreibung
------  ----   ---     ----        -----------
+0x00   N+1   ASCIIZ  Name        Null-terminierter String (Länge variabel)
+N+1      4   DWORD   NameFlags   Flags (typisch 0x00070010)
```

NameFlags typische Werte:
```
0x00070010  RF_Public | RF_LoadForClient | RF_LoadForServer | RF_LoadForEdit
```

**Lesen:** für jeden der NameCount Einträge: ReadString() + Read(4).

---

## 4. Import Table (ImportOffset)

Jeder Eintrag = **FObjectImport** (28 Bytes):

```
Offset  Size  Typ    Feld             Beschreibung
------  ----  ---    ----             -----------
+0x00     8   FName  ClassPackage     Package der Klasse (Index + Number)
+0x08     8   FName  ClassName        Klassenname (Index + Number)
+0x10     4   INT    PackageIndex     Outer-Objekt Index (negativ = Import, 0 = none)
+0x18     8   FName  ObjectName       Name des importierten Objekts
```

**FName** = 2x INT (je 4 Bytes):
- `Index`: Index in die NameTable (INT, kann negativ sein für spezielle Namen)
- `Number`: Instanz-Nummer (0 für erste Instanz, 1 für zweite usw.)

**Lesen:** 7 × Read(4) = 28 Bytes pro Import-Eintrag.

---

## 5. Export Table (ExportOffset)

Jeder Eintrag = **FObjectExport** (variabel, abhängig von FileVersion):

**Bei FileVersion >= 0x3C (60) — gilt für RS3:**

```
Offset  Size  Typ    Feld             Beschreibung
------  ----  ---    ----             -----------
+0x00     4   INT    ClassIndex       Klasse (0 = UClass, neg = Import, pos = Export)
+0x04     4   INT    SuperIndex       Super/Parent-Klasse
+0x08     4   INT    PackageIndex     Outer/Owner-Objekt
+0x0C     8   FName  ObjectName       Name des Objekts (Index + Number)
+0x14     4   DWORD  ObjectFlags      Object-Flags (RF_*)
+0x18     4   INT    SerialSize       Größe der serialisierten Daten in Bytes
+0x1C     4   INT    SerialOffset     Datei-Offset zu den serialisierten Daten
```

**Nur bei FileVersion >= 0x40 (64):**

```
+0x20     4   DWORD  ExportFlags      Zusätzliche Export-Flags
+0x24     4   INT    GenerationNetObjectCount  (Netzwerk-relevant)
```

**Bei RS3 (v118, Licensee 0x15) zusätzlich:**

```
+0x28    16   GUID   PackageGuid      GUID (nur wenn ExportFlags & 0x4)
```

**Lesen pro Eintrag:** mindestens 7 × Read(4) = 28 Bytes, je nach Flags mehr.

### ObjectFlags (RF_*) wichtigste Bits

```
0x00000001  RF_Transactional
0x00000002  RF_Unreachable
0x00000004  RF_Public
0x00000008  RF_TagImp
0x00000010  RF_TagExp
0x00000020  RF_Obsolete
0x00000040  RF_TagGarbage
0x00000080  RF_Final
0x00000100  RF_PerObjectLocalized
0x00000200  RF_NeedLoad
0x00000400  RF_HighlightedName
0x00000800  RF_EliminateObject
0x00001000  RF_RemappedName
0x00002000  RF_StateChanged
0x00004000  RF_InSingularFunc
0x00008000  RF_Suppress
0x00010000  RF_InEndState
0x00020000  RF_Transient
0x00040000  RF_PreLoading
0x00080000  RF_LoadForClient
0x00100000  RF_LoadForServer
0x00200000  RF_LoadForEdit
0x00400000  RF_Standalone
0x00800000  RF_NotForClient
0x01000000  RF_NotForServer
0x02000000  RF_NotForEdit
0x04000000  RF_Destroyed
0x08000000  RF_NeedPostLoad
0x10000000  RF_HasStack
0x20000000  RF_Native
0x40000000  RF_Marked
0x80000000  RF_ErrorShutdown
```

---

## 6. Object Data (ab SerialOffset / SerialSize)

Jedes Export-Objekt hat serialisierte Daten an `SerialOffset` mit `SerialSize` Bytes.
Das Format hängt von der Klasse ab:

### 6a. Texture (UTexture / Texture)

```
Offset   Size   Feld              Beschreibung
------   ----   ----              -----------
+0x00      4   INT   MipCount      Anzahl Mip-Level
[Loop MipCount:]
  +0x00    4   INT   DataSize      Größe der Mip-Daten
  +0x04    N   BYTE  Data[N]       Rohe Textur-Daten (DXT1/3/5 oder Xbox-Swizzled)
  +N        4  INT   USize         Breite (Pixel)
  +N+4      4  INT   VSize         Höhe (Pixel)
  +N+8      1  BYTE  UBits         log2(USize)
  +N+9      1  BYTE  VBits         log2(VSize)
```

> ⚠️ Xbox-Texturen sind **geswizzled** (Morton-Order). Muss für PC deswizzled werden.
> Xbox nutzt außerdem eigene DXT-Varianten.

### 6b. Static Mesh (UStaticMesh)

Struktur komplex, enthält:
- Vertex Buffer (Xbox: Interleaved, PC: Separated)
- Index Buffer (Xbox: 16-bit, PC: 16-bit — kompatibel)
- Collision-Daten (KMesh/MCD-Format, identisch)
- LOD-Sektionen

### 6c. Sound (USound / UAX)

Xbox: XMA-Format oder ADPCM (Dare Audio Engine)
PC: MP3 oder PCM WAV
→ **Nicht direkt portierbar**, Audio muss neu kodiert werden.

---

## 7. Generations Table (HeritageOffset)

Array von **FGenerationInfo** (HeritageCount Einträge, je 8 Bytes):

```
+0x00   4   INT   ExportCount   Export-Anzahl dieser Generation
+0x04   4   INT   NameCount     Name-Anzahl dieser Generation
```

---

## 8. Xbox→PC Port: Notwendige Patches

### Am Header (Option A — Datei patchen):

| Schritt | Aktion |
|---------|--------|
| 1 | Erste 4 Bytes (Xbox-Extra-DWORD) entfernen |
| 2 | LicenseeVersion: `0x0015` → `0x000D` |
| 3 | Alle Datei-Offsets im Header um 4 dekrementieren: NameOffset, ExportOffset, ImportOffset, HeritageOffset, SerialOffset in jedem Export-Eintrag |

### An den Objekt-Daten:

| Klasse | Aktion |
|--------|--------|
| Texture | Xbox-Swizzling rückgängig machen (per-Miplevel) |
| Sound | XMA/ADPCM → PCM/MP3 konvertieren |
| StaticMesh | Vertex-Buffer-Layout ggf. anpassen |
| Level/Map | BSP-Lightmaps: Xbox-Format vs. PC-Format prüfen |

### An der engine.dll (Option B — Loader patchen):

Offset in engine.dll wo `cmp eax, 0x0D` steht (Licensee-Check):
→ Ändern zu `NOP` + `JMP always-skip` damit der Extra-Read-Branch immer
   übersprungen wird, unabhängig vom Licensee-Wert.

