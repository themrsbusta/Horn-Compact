import com.android.tools.smali.dexlib2.DexFileFactory;
import com.android.tools.smali.dexlib2.base.BaseMethodParameter;
import com.android.tools.smali.dexlib2.iface.*;
import com.android.tools.smali.dexlib2.iface.debug.DebugItem;
import com.android.tools.smali.dexlib2.iface.instruction.Instruction;
import com.android.tools.smali.dexlib2.rewriter.*;
import java.io.File;
import java.nio.file.Files;
import java.util.Collections;
import java.util.List;
import java.util.Set;

/** Remove DEX debug events and parameter debug names, retaining code and symbols. */
public final class StripDebug {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("input.dex output.dex");
        File input = new File(args[0]), output = new File(args[1]);
        if (!input.isFile() || Files.exists(output.toPath())) {
            throw new IllegalArgumentException("Input must exist and output must be new");
        }
        DexFile dex = DexFileFactory.loadDexFile(input, null);
        RewriterModule module = new RewriterModule() {
            @Override public Rewriter<MethodImplementation> getMethodImplementationRewriter(Rewriters r) {
                return original -> new MethodImplementation() {
                    public int getRegisterCount() { return original.getRegisterCount(); }
                    public Iterable<? extends Instruction> getInstructions() { return original.getInstructions(); }
                    public List<? extends TryBlock<? extends ExceptionHandler>> getTryBlocks() {
                        return original.getTryBlocks();
                    }
                    public Iterable<? extends DebugItem> getDebugItems() { return Collections.emptyList(); }
                };
            }
            @Override public Rewriter<MethodParameter> getMethodParameterRewriter(Rewriters r) {
                Rewriter<MethodParameter> original = super.getMethodParameterRewriter(r);
                return p -> {
                    MethodParameter q = original.rewrite(p);
                    return new BaseMethodParameter() {
                        public String getType() { return q.getType(); }
                        public Set<? extends Annotation> getAnnotations() { return q.getAnnotations(); }
                        public String getName() { return null; }
                        public String getSignature() { return null; }
                    };
                };
            }
        };
        DexFile rewritten = new DexRewriter(module).getDexFileRewriter().rewrite(dex);
        DexFileFactory.writeDexFile(output.getAbsolutePath(), rewritten);
    }
}
