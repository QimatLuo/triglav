import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.listing.Function;
public class NoRet extends GhidraScript {
  public void run() throws Exception {
    for (String s : getScriptArgs()) {
      var a = toAddr(Long.parseLong(s, 16));
      new DisassembleCommand(a, null, true).applyTo(currentProgram, monitor);
      Function f = getFunctionAt(a); if (f == null) f = createFunction(a, null);
      if (f != null) { f.setNoReturn(true); println("noreturn " + s); }
    }
  }
}
