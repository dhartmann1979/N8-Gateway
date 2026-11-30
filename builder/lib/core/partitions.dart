// N8 Gateway Image-Builder – Partitionstabelle (MBR und GPT) eines Disk-Images lesen.
import 'dart:io';
import 'dart:typed_data';

class Partition {
  Partition({required this.number, required this.startLba, required this.sectors, required this.type, this.sectorSize = 512});

  /// 1-basiert wie unter Linux (sdX1, sdX2 …)
  final int number;
  final int startLba;
  final int sectors;

  /// MBR: Typ als Hex (z. B. "0c"), GPT: Typ-GUID in Kleinbuchstaben
  final String type;
  final int sectorSize;

  int get offset => startLba * sectorSize;
  int get size => sectors * sectorSize;

  bool get maybeFat {
    const mbrFat = {'01', '04', '06', '0b', '0c', '0e', 'ef'};
    return mbrFat.contains(type) ||
        type == 'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7' || // Microsoft Basic Data
        type == 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b'; // EFI System
  }

  @override
  String toString() => 'Partition $number (Typ $type, Start ${startLba * sectorSize}, ${size ~/ 1024} KiB)';
}

class PartitionError implements Exception {
  PartitionError(this.message);
  final String message;
  @override
  String toString() => message;
}

String _guid(Uint8List b) {
  String h(int i) => b[i].toRadixString(16).padLeft(2, '0');
  // Die ersten drei Felder sind little-endian gespeichert
  return '${h(3)}${h(2)}${h(1)}${h(0)}-${h(5)}${h(4)}-${h(7)}${h(6)}-${h(8)}${h(9)}-'
      '${h(10)}${h(11)}${h(12)}${h(13)}${h(14)}${h(15)}';
}

List<Partition> readPartitions(RandomAccessFile f) {
  f.setPositionSync(0);
  final mbr = f.readSync(512);
  if (mbr.length < 512 || mbr[510] != 0x55 || mbr[511] != 0xAA) {
    throw PartitionError('Keine Partitionstabelle gefunden – ist das ein Disk-Image (.img)?');
  }
  final bd = ByteData.sublistView(mbr);
  final out = <Partition>[];
  var gpt = false;
  for (var i = 0; i < 4; i++) {
    final o = 446 + i * 16;
    final type = mbr[o + 4];
    if (type == 0) continue;
    if (type == 0xEE) {
      gpt = true;
      break;
    }
    final start = bd.getUint32(o + 8, Endian.little);
    final count = bd.getUint32(o + 12, Endian.little);
    if (start == 0 || count == 0) continue;
    // Erweiterte Partitionen (05/0f/85) kommen in DietPi-Images nicht vor – nur primäre lesen
    if (type == 0x05 || type == 0x0F || type == 0x85) continue;
    out.add(Partition(number: i + 1, startLba: start, sectors: count, type: type.toRadixString(16).padLeft(2, '0')));
  }
  if (!gpt) return out;

  f.setPositionSync(512);
  final hdr = f.readSync(512);
  if (String.fromCharCodes(hdr.sublist(0, 8)) != 'EFI PART') throw PartitionError('GPT-Kopf ungültig');
  final hb = ByteData.sublistView(hdr);
  final entriesLba = hb.getUint64(72, Endian.little);
  final count = hb.getUint32(80, Endian.little);
  final esize = hb.getUint32(84, Endian.little);
  if (esize < 128 || count > 1024) throw PartitionError('GPT-Einträge ungültig');
  f.setPositionSync(entriesLba * 512);
  final raw = f.readSync(count * esize);
  final gptOut = <Partition>[];
  for (var i = 0; i < count; i++) {
    final e = Uint8List.sublistView(raw, i * esize, i * esize + esize);
    if (e.every((b) => b == 0)) continue;
    final eb = ByteData.sublistView(e);
    final first = eb.getUint64(32, Endian.little);
    final last = eb.getUint64(40, Endian.little);
    gptOut.add(Partition(number: i + 1, startLba: first, sectors: last - first + 1, type: _guid(Uint8List.sublistView(e, 0, 16))));
  }
  return gptOut;
}
