import java.io.File;
import com.android.tools.smali.dexlib2.*;
import com.android.tools.smali.dexlib2.iface.*;
import com.android.tools.smali.dexlib2.writer.pool.DexPool;
import com.android.tools.smali.dexlib2.writer.io.FileDataStore;
import com.android.tools.smali.smali.*;

/** Assemble/replace exactly the requested class; preserve every other class. */
public final class PatchClass {
    public static void main(String[] args) throws Exception {
        SmaliOptions options = new SmaliOptions();
        options.apiLevel = 28;
        options.outputDexFile = args[2] + ".one-class.dex";
        if (!Smali.assemble(options, args[1])) throw new IllegalStateException("Assembly failed");
        DexFile original = DexFileFactory.loadDexFile(new File(args[0]), Opcodes.forApi(28));
        DexFile replacement = DexFileFactory.loadDexFile(new File(options.outputDexFile), Opcodes.forApi(28));
        if (replacement.getClasses().size() != 1) throw new IllegalStateException("Expected one class");
        ClassDef edited = replacement.getClasses().iterator().next();
        if (!edited.getType().equals(args[3])) throw new IllegalStateException("Wrong class");
        DexPool pool = new DexPool(Opcodes.forApi(28));
        int replaced = 0;
        for (ClassDef cls : original.getClasses()) {
            if (cls.getType().equals(edited.getType())) { pool.internClass(edited); replaced++; }
            else pool.internClass(cls);
        }
        if (replaced != 1) throw new IllegalStateException("Class not uniquely replaced");
        pool.writeTo(new FileDataStore(new File(args[2])));
        System.out.println("Replaced " + args[3] + "; retained " + (original.getClasses().size()-1) + " other classes");
    }
}
