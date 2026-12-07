import java.nio.file.Files;
import java.nio.file.Path;
import com.android.tools.smali.dexlib2.Opcodes;
import com.android.tools.smali.dexlib2.dexbacked.CDexBackedDexFile;
import com.android.tools.smali.dexlib2.writer.pool.DexPool;

/** Re-encode vdexExtractor's unquickened CompactDex using dexlib2's reader. */
public final class RecoverDex {
    public static void main(String[] args) throws Exception {
        CDexBackedDexFile dex = new CDexBackedDexFile(Opcodes.forApi(28),
                Files.readAllBytes(Path.of(args[0])));
        DexPool.writeTo(args[1], dex);
        System.out.println(args[0] + " -> " + args[1] + ": " + dex.getClasses().size() + " classes");
    }
}
