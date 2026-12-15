import ghidra.app.script.GhidraScript;
import ghidra.app.util.cparser.C.CParser;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.ApplyFunctionSignatureCmd;
import ghidra.program.model.address.*;
import ghidra.program.model.data.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;
import java.io.*;
import java.nio.file.*;
import java.util.*;
public class Types extends GhidraScript {
  public void run() throws Exception {
    DataTypeManager dtm = currentProgram.getDataTypeManager();
    String hdr = Files.readString(Path.of("/gh/mini.h"));
    List<String[]> sigs = new ArrayList<>();
    StringBuilder sb = new StringBuilder(hdr);
    for (String l : Files.readAllLines(Path.of("/gh/sigs.tsv"))) {
      String[] p = l.split("\t"); if (p.length < 2) continue;
      sigs.add(p);
      sb.append(p[1].replaceFirst("(\\w+)\\(", "F_" + p[0] + "(")).append("\n");
    }
    CParser parser = new CParser(dtm, true, null);
    parser.parse(sb.toString());
    println("parsed; functions " + parser.getFunctions().size());
    // functions at every method address
    Listing listing = currentProgram.getListing();
    AddressSet starts = new AddressSet();
    for (String l : Files.readAllLines(Path.of("/gh/labels.tsv"))) {
      String[] p = l.split("\t");
      if (p[1].equals("F")) starts.add(toAddr(Long.parseLong(p[0], 16)));
    }
    Function thr = createFunctionAt(0x233a968L); if (thr != null) thr.setNoReturn(true);
    int n = 0;
    for (Address a : starts.getAddresses(true)) {
      if (listing.getInstructionAt(a) == null) new DisassembleCommand(a, new AddressSet(a, a.add(3)), false).applyTo(currentProgram, monitor);
      n++;
    }
    println("disassembled entries " + n);
    int f = 0;
    for (Address a : starts.getAddresses(true)) {
      if (getFunctionAt(a) == null) {
        try { listing.createFunction(null, a, new AddressSet(a, a.add(3)), SourceType.IMPORTED); f++; } catch (Exception e) {}
      }
    }
    println("stub functions " + f);
    int ok = 0;
    Map<String, ghidra.program.model.data.FunctionDefinition> fns = new HashMap<>();
    for (var e : parser.getFunctions().entrySet()) if (e.getValue() instanceof FunctionDefinition fd) fns.put(e.getKey(), fd);
    for (String[] p : sigs) {
      FunctionDefinition fd = fns.get("F_" + p[0]);
      Function fn = getFunctionAt(toAddr(Long.parseLong(p[0], 16)));
      if (fd == null || fn == null) continue;
      String name = fn.getName();
      if (new ApplyFunctionSignatureCmd(fn.getEntryPoint(), fd, SourceType.USER_DEFINED).applyTo(currentProgram, monitor)) ok++;
      fn.setName(name, SourceType.USER_DEFINED);
    }
    println("signatures applied " + ok);
  }
  Function createFunctionAt(long off) throws Exception {
    Address a = toAddr(off);
    new DisassembleCommand(a, null, true).applyTo(currentProgram, monitor);
    Function f = getFunctionAt(a);
    return f != null ? f : createFunction(a, null);
  }
}
