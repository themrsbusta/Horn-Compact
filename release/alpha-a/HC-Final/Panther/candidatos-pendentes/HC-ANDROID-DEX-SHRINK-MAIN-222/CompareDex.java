import com.android.tools.smali.dexlib2.DexFileFactory;
import com.android.tools.smali.dexlib2.iface.ClassDef;
import com.android.tools.smali.baksmali.BaksmaliOptions;
import com.android.tools.smali.baksmali.Adaptors.ClassDefinition;
import com.android.tools.smali.baksmali.formatter.BaksmaliWriter;
import java.io.File;
import java.io.StringWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import java.util.TreeMap;

/** Compare canonical disassembly with debug information disabled. */
public final class CompareDex {
    static Map<String, ClassDef> classes(String path) throws Exception {
        Map<String, ClassDef> result = new TreeMap<>();
        for (ClassDef c : DexFileFactory.loadDexFile(new File(path), null).getClasses()) {
            if (result.put(c.getType(), c) != null) throw new IllegalStateException("Duplicate class");
        }
        return result;
    }
    static String disassemble(ClassDef c) throws Exception {
        BaksmaliOptions options = new BaksmaliOptions();
        options.apiLevel = 35;
        options.debugInfo = false;
        options.sequentialLabels = true;
        options.accessorComments = false;
        options.localsDirective = true;
        StringWriter text = new StringWriter();
        BaksmaliWriter writer = new BaksmaliWriter(text);
        ClassDefinition definition = new ClassDefinition(options, c);
        definition.writeTo(writer);
        writer.flush();
        if (definition.hadValidationErrors()) throw new IllegalStateException("Invalid class " + c.getType());
        // dexlib may omit explicit static default values when rewriting a DEX.
        // Normalize only values identical to the VM's default initialization.
        StringBuilder normalized = new StringBuilder();
        for (String line : text.toString().split("\\R")) {
            if (line.isBlank()) continue;
            if (line.startsWith(".field ") && line.contains(" static ") &&
                (line.matches(".*:Z = false$") || line.matches(".*:(L[^;]+;|\\[[^ ]+) = null$"))) {
                line = line.substring(0, line.lastIndexOf(" = "));
            }
            normalized.append(line).append('\n');
        }
        return normalized.toString();
    }
    public static void main(String[] args) throws Exception {
        if (args.length < 2 || args.length > 3) throw new IllegalArgumentException("original.dex candidate.dex [diff-dir]");
        Map<String, ClassDef> a = classes(args[0]), b = classes(args[1]);
        if (!a.keySet().equals(b.keySet())) throw new IllegalStateException("Class inventory differs");
        int mismatches = 0;
        for (String name : a.keySet()) {
            String before = disassemble(a.get(name)), after = disassemble(b.get(name));
            if (!before.equals(after)) {
                if (mismatches < 10) System.out.println("DIFF " + name);
                mismatches++;
                if (args.length == 3) {
                    Path dir = Path.of(args[2]);
                    if (!Files.isDirectory(dir)) throw new IllegalArgumentException("Diff directory missing");
                    String stem = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                        .digest(name.getBytes(StandardCharsets.UTF_8)));
                    Files.writeString(dir.resolve(stem+".before.smali"), before);
                    Files.writeString(dir.resolve(stem+".after.smali"), after);
                }
            }
        }
        System.out.println("classes=" + a.size() + " mismatches=" + mismatches);
        if (mismatches != 0) System.exit(1);
    }
}
