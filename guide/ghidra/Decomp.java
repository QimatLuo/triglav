import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.*;
public class Decomp extends GhidraScript {
  public void run() throws Exception {
    String[] a = getScriptArgs();
    BufferedReader r = new BufferedReader(new FileReader(a[0]));
    PrintWriter out = new PrintWriter(new FileWriter(a[1]));
    DecompInterface d = new DecompInterface();
    d.toggleCCode(true); d.toggleSyntaxTree(false);
    d.openProgram(currentProgram);
    String line;
    while ((line = r.readLine()) != null) {
      line = line.trim(); if (line.isEmpty()) continue;
      Address ad = toAddr(Long.parseLong(line, 16));
      Function f = getFunctionAt(ad);
      if (f == null) {
        new DisassembleCommand(ad, null, true).applyTo(currentProgram, monitor);
        f = createFunction(ad, null);
      }
      if (f == null) { out.println("// cannot create function at " + line); continue; }
      DecompileResults res = d.decompileFunction(f, 120, monitor);
      out.println("// ===== " + line + " " + f.getName());
      out.println(res.decompileCompleted() ? res.getDecompiledFunction().getC() : "// failed: " + res.getErrorMessage());
    }
    out.close();
  }
}
