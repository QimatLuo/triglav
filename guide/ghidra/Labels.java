import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.symbol.SourceType;
import java.io.*;
public class Labels extends GhidraScript {
  public void run() throws Exception {
    BufferedReader r = new BufferedReader(new FileReader("/gh/labels.tsv"));
    String line; int n = 0;
    var st = currentProgram.getSymbolTable();
    while ((line = r.readLine()) != null) {
      String[] p = line.split("\t");
      Address a = toAddr(Long.parseLong(p[0], 16));
      try { st.createLabel(a, p[2], SourceType.IMPORTED).setPrimary(); n++; } catch (Exception e) {}
    }
    println("labels " + n + " base " + currentProgram.getImageBase());
  }
}
